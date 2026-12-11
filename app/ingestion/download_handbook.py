"""CLI: download the GitLab handbook at the pinned commit and manage the dev-subset manifest.

    python -m app.ingestion.download_handbook fetch    # rebuild the corpus from the manifest
    python -m app.ingestion.download_handbook select   # (re)choose the subset, write manifest

`fetch` is what everyone runs. `select` is run deliberately, when the corpus definition in
config/corpus.toml changes; its output (the manifest) is committed.
Traces: FR-ING-1, FR-ING-5, FR-ING-7.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from app.ingestion.corpus_config import DEFAULT_CORPUS_CONFIG, load_corpus_config
from app.ingestion.sources import gitlab_handbook as hb

RAW_DIR = Path("data/raw/handbook")  # git-ignored


def cmd_select(config: Path) -> int:
    cfg, sub = load_corpus_config(config)
    root = hb.fetch(cfg, RAW_DIR)
    all_docs = hb.describe(root, cfg)
    subset = hb.select_subset(all_docs, sub)
    manifest = hb.build_manifest(cfg, sub, subset)

    out = Path(sub.manifest_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"handbook pages at {cfg.commit[:12]}: {len(all_docs)}")
    print(f"selected: {len(subset)} -> {out}")
    for dept, n in sorted(Counter(d.department for d in subset).items()):
        print(f"  {dept:<12} {n}")
    return 0


def cmd_fetch(config: Path) -> int:
    cfg, sub = load_corpus_config(config)
    manifest = json.loads(Path(sub.manifest_path).read_text(encoding="utf-8"))
    if manifest["commit"] != cfg.commit:
        print("manifest commit differs from config; run `select` first", file=sys.stderr)
        return 1
    root = hb.fetch(cfg, RAW_DIR)
    problems = hb.verify(root, manifest, cfg.content_dir)
    for p in problems:
        print(p, file=sys.stderr)
    if problems:
        return 1
    print(f"ok: {manifest['document_count']} documents verified at {cfg.commit[:12]}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["fetch", "select"])
    parser.add_argument("--config", type=Path, default=DEFAULT_CORPUS_CONFIG)
    args = parser.parse_args(argv)
    return cmd_select(args.config) if args.command == "select" else cmd_fetch(args.config)


if __name__ == "__main__":
    raise SystemExit(main())
