"""Unit tests for the handbook source (no network: a fake handbook tree on disk).

Traces: FR-ING-1 (pinned approved source), FR-ING-5 (metadata), FR-ING-7 (content hash).
"""

import json
from pathlib import Path

import pytest

from app.ingestion.corpus_config import load_corpus_config
from app.ingestion.sources import gitlab_handbook as hb

pytestmark = pytest.mark.unit

SHA = "a" * 40
DEPTS = {"hr": ["people-group"], "finance": ["finance"]}


def _cfg(**over) -> hb.HandbookConfig:
    base = dict(
        source_id="gitlab-handbook",
        repo_url="https://example.com/handbook.git",
        commit=SHA,
        content_dir="content/handbook",
        site_base_url="https://handbook.example.com/handbook/",
        license="CC BY-SA 4.0",
        attribution="test",
        departments=DEPTS,
    )
    return hb.HandbookConfig(**(base | over))


def _sub(**over) -> hb.SubsetConfig:
    base = dict(
        manifest_path="unused.json",
        seed="s1",
        min_bytes=10,
        max_bytes=10_000,
        include_index_pages=False,
        quotas={"hr": 2, "finance": 1},
    )
    return hb.SubsetConfig(**(base | over))


def _page(title: str, body: str = "x" * 50) -> str:
    return f'---\ntitle: "{title}"\n---\n\n{body}\n'


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    files = {
        "people-group/leave.md": _page("Leave"),
        "people-group/benefits.md": _page("Benefits"),
        "people-group/pto.md": _page("PTO"),
        "people-group/_index.md": _page("People Group"),
        "people-group/stub.md": "tiny",
        "finance/expenses.md": _page("Expenses"),
        "finance/travel.md": _page("Travel"),
        "marketing/brand.md": _page("Brand"),
    }
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
    return tmp_path


# ---- config guards ----


@pytest.mark.parametrize("bad", ["main", "HEAD", "abc123", "A" * 40])
def test_commit_must_be_full_sha(bad):
    with pytest.raises(ValueError):
        _cfg(commit=bad)


def test_repo_url_must_be_https():
    with pytest.raises(ValueError):
        _cfg(repo_url="http://example.com/handbook.git")


def test_real_corpus_config_loads():
    cfg, sub = load_corpus_config()
    assert cfg.commit and sum(sub.quotas.values()) == 200


# ---- metadata ----


def test_content_hash_ignores_line_endings():
    assert hb.content_hash(b"a\r\nb\r\n") == hb.content_hash(b"a\nb\n")


def test_content_hash_detects_real_change():
    assert hb.content_hash(b"a\nb\n") != hb.content_hash(b"a\nc\n")


@pytest.mark.parametrize(
    ("text", "title"),
    [
        ('---\ntitle: "Anti-Harassment Policy"\n---\nbody', "Anti-Harassment Policy"),
        ("---\ntitle: Finance\n---\n", "Finance"),
        ("no front matter\ntitle: nope", ""),
    ],
)
def test_parse_title(text, title):
    assert hb.parse_title(text) == title


@pytest.mark.parametrize(
    ("rel", "doc_id", "url"),
    [
        ("people-group/leave.md", "people-group/leave", "https://h/handbook/people-group/leave/"),
        ("finance/_index.md", "finance", "https://h/handbook/finance/"),
    ],
)
def test_doc_id_and_url(rel, doc_id, url):
    assert hb.doc_id_for(rel) == doc_id
    assert hb.url_for(doc_id, "https://h/handbook/") == url


def test_unknown_folder_is_unassigned():
    assert hb.department_for("marketing/brand.md", DEPTS) == hb.UNASSIGNED
    assert hb.department_for("people-group/leave.md", DEPTS) == "hr"


def test_describe_records_metadata(tree):
    docs = {d.doc_id: d for d in hb.describe(tree, _cfg())}
    leave = docs["people-group/leave"]
    assert leave.title == "Leave"
    assert leave.department == "hr"
    assert leave.source_path == "content/handbook/people-group/leave.md"
    assert leave.url == "https://handbook.example.com/handbook/people-group/leave/"
    assert len(leave.sha256) == 64


# ---- selection ----


def test_selection_meets_quotas_and_filters(tree):
    chosen = hb.select_subset(hb.describe(tree, _cfg()), _sub())
    depts = [d.department for d in chosen]
    assert depts.count("hr") == 2 and depts.count("finance") == 1
    paths = {d.source_path for d in chosen}
    assert not any(p.endswith("_index.md") or p.endswith("stub.md") for p in paths)
    assert not any("marketing" in p for p in paths)  # unassigned never selected


def test_selection_is_deterministic_and_order_independent(tree):
    docs = hb.describe(tree, _cfg())
    first = hb.select_subset(docs, _sub())
    again = hb.select_subset(list(reversed(docs)), _sub())
    assert first == again


def test_selection_changes_with_seed(tree):
    docs = hb.describe(tree, _cfg())
    picks = {tuple(d.doc_id for d in hb.select_subset(docs, _sub(seed=s))) for s in "abcdefgh"}
    assert len(picks) > 1


def test_selection_fails_loudly_when_quota_too_big(tree):
    with pytest.raises(ValueError, match="finance"):
        hb.select_subset(hb.describe(tree, _cfg()), _sub(quotas={"finance": 5}))


# ---- manifest + verify ----


def test_manifest_round_trip_verifies(tree):
    cfg, sub = _cfg(), _sub()
    manifest = hb.build_manifest(cfg, sub, hb.select_subset(hb.describe(tree, cfg), sub))
    manifest = json.loads(json.dumps(manifest))  # as if read back from disk
    assert manifest["commit"] == SHA and manifest["document_count"] == 3
    assert hb.verify(tree, manifest, cfg.content_dir) == []


def test_verify_detects_changed_and_missing_files(tree):
    cfg, sub = _cfg(), _sub(quotas={"hr": 3})
    manifest = hb.build_manifest(cfg, sub, hb.select_subset(hb.describe(tree, cfg), sub))
    (tree / "people-group/leave.md").write_text(_page("Leave", "tampered"), encoding="utf-8")
    (tree / "people-group/pto.md").unlink()
    problems = hb.verify(tree, manifest, cfg.content_dir)
    assert "hash mismatch: content/handbook/people-group/leave.md" in problems
    assert "missing: content/handbook/people-group/pto.md" in problems
