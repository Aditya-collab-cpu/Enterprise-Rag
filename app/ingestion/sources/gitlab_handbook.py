"""GitLab handbook source: fetch a pinned version, describe every page, pick a dev subset.

Traces:
- FR-ING-1: one approved source, fetched at a pinned commit.
- FR-ING-5: per-document metadata (doc ID, version, source URL, title, owning department).
- FR-ING-7: content hash per document, so later ingestion re-processes only changed docs.

Downloaded files are untrusted data: they are only read and hashed, never executed.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess  # noqa: S404 - git is called with fixed arguments, no shell
from dataclasses import asdict, dataclass
from pathlib import Path

_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_TITLE_RE = re.compile(r"""^title:\s*["']?(?P<title>.*?)["']?\s*$""")

UNASSIGNED = "unassigned"


@dataclass(frozen=True)
class HandbookConfig:
    source_id: str
    repo_url: str
    commit: str
    content_dir: str
    site_base_url: str
    license: str
    attribution: str
    departments: dict[str, list[str]]

    def __post_init__(self) -> None:
        if not _SHA_RE.match(self.commit):
            raise ValueError(f"commit must be a full 40-char SHA, got {self.commit!r}")
        if not self.repo_url.startswith("https://"):
            raise ValueError("repo_url must use https://")


@dataclass(frozen=True)
class SubsetConfig:
    manifest_path: str
    seed: str
    min_bytes: int
    max_bytes: int
    include_index_pages: bool
    quotas: dict[str, int]


@dataclass(frozen=True)
class HandbookDoc:
    doc_id: str  # stable ID, e.g. "people-group/anti-harassment"
    source_path: str  # path inside the handbook repo
    url: str  # public page URL, used for citations
    title: str
    department: str
    size_bytes: int
    sha256: str  # hash of LF-normalised content (same on Windows and Linux)


# ---------- fetch ----------


def _git(*args: str, cwd: Path) -> None:
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("git is not installed")
    subprocess.run([git, *args], cwd=cwd, check=True, capture_output=True)  # noqa: S603


def fetch(cfg: HandbookConfig, dest: Path) -> Path:
    """Shallow, sparse fetch of only the handbook content at the pinned commit.

    Returns the handbook content root. Safe to re-run: it re-checks-out the pinned commit.
    """
    dest.mkdir(parents=True, exist_ok=True)
    if not (dest / ".git").exists():
        _git("init", "-q", cwd=dest)
        _git("remote", "add", "origin", cfg.repo_url, cwd=dest)
    # Keep LF line endings: otherwise Windows checkouts get CRLF and different bytes.
    _git("config", "core.autocrlf", "false", cwd=dest)
    _git("sparse-checkout", "set", cfg.content_dir, cwd=dest)
    _git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", cfg.commit, cwd=dest)
    _git("checkout", "-q", "--force", cfg.commit, cwd=dest)
    return dest / cfg.content_dir


# ---------- describe ----------


def content_hash(data: bytes) -> str:
    """SHA-256 of the content with line endings normalised to LF."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def parse_title(text: str) -> str:
    """Title from YAML front matter (`title: ...`), or "" if absent."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return ""
    for line in lines[1:]:
        if line.strip() == "---":
            break
        m = _TITLE_RE.match(line)
        if m:
            return m.group("title").strip()
    return ""


def department_for(rel_path: str, departments: dict[str, list[str]]) -> str:
    """Owning department from the top-level folder; unknown folders are unassigned."""
    top = rel_path.split("/", 1)[0]
    for dept, folders in departments.items():
        if top in folders:
            return dept
    return UNASSIGNED


def doc_id_for(rel_path: str) -> str:
    """'people-group/x.md' -> 'people-group/x'; 'finance/_index.md' -> 'finance'."""
    stem = rel_path.removesuffix(".md")
    if stem == "_index":
        return ""
    return stem.removesuffix("/_index")


def url_for(doc_id: str, site_base_url: str) -> str:
    return f"{site_base_url.rstrip('/')}/{doc_id}/" if doc_id else site_base_url


def describe(root: Path, cfg: HandbookConfig) -> list[HandbookDoc]:
    """Describe every Markdown page under the handbook root, sorted by path."""
    docs: list[HandbookDoc] = []
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root).as_posix()
        data = path.read_bytes()
        doc_id = doc_id_for(rel)
        docs.append(
            HandbookDoc(
                doc_id=doc_id,
                source_path=f"{cfg.content_dir}/{rel}",
                url=url_for(doc_id, cfg.site_base_url),
                title=parse_title(data.decode("utf-8", errors="replace")),
                department=department_for(rel, cfg.departments),
                size_bytes=len(data),
                sha256=content_hash(data),
            )
        )
    return docs


# ---------- select ----------


def _rank(seed: str, doc: HandbookDoc) -> str:
    """Stable pseudo-random order: same seed + same doc -> same rank, on any machine."""
    return hashlib.sha256(f"{seed}:{doc.source_path}".encode()).hexdigest()


def select_subset(docs: list[HandbookDoc], sub: SubsetConfig) -> list[HandbookDoc]:
    """Deterministic, department-balanced subset. Raises if a quota cannot be met."""
    chosen: list[HandbookDoc] = []
    for dept, quota in sub.quotas.items():
        pool = [
            d
            for d in docs
            if d.department == dept
            and sub.min_bytes <= d.size_bytes <= sub.max_bytes
            and (sub.include_index_pages or not d.source_path.endswith("/_index.md"))
        ]
        if len(pool) < quota:
            raise ValueError(f"department {dept!r}: only {len(pool)} eligible pages, need {quota}")
        chosen.extend(sorted(pool, key=lambda d: _rank(sub.seed, d))[:quota])
    return sorted(chosen, key=lambda d: d.source_path)


# ---------- manifest ----------


def build_manifest(cfg: HandbookConfig, sub: SubsetConfig, docs: list[HandbookDoc]) -> dict:
    return {
        "manifest_version": 1,
        "source_id": cfg.source_id,
        "repo_url": cfg.repo_url,
        "commit": cfg.commit,
        "license": cfg.license,
        "attribution": cfg.attribution,
        "selection": {
            "seed": sub.seed,
            "min_bytes": sub.min_bytes,
            "max_bytes": sub.max_bytes,
            "include_index_pages": sub.include_index_pages,
            "quotas": sub.quotas,
        },
        "document_count": len(docs),
        "documents": [asdict(d) for d in docs],
    }


def verify(root: Path, manifest: dict, content_dir: str) -> list[str]:
    """Check local files against the manifest. Returns problems (empty list = all good)."""
    problems: list[str] = []
    for d in manifest["documents"]:
        rel = d["source_path"].removeprefix(content_dir + "/")
        path = root / rel
        if not path.is_file():
            problems.append(f"missing: {d['source_path']}")
        elif content_hash(path.read_bytes()) != d["sha256"]:
            problems.append(f"hash mismatch: {d['source_path']}")
    return problems
