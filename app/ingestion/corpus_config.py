"""Load the corpus definition from config/corpus.toml (config-driven, versioned in git)."""

import tomllib
from pathlib import Path

from app.ingestion.sources.gitlab_handbook import HandbookConfig, SubsetConfig

DEFAULT_CORPUS_CONFIG = Path("config/corpus.toml")


def _load(path: Path) -> dict:
    with path.open("rb") as f:
        return tomllib.load(f)


def load_corpus_config(path: Path = DEFAULT_CORPUS_CONFIG) -> tuple[HandbookConfig, SubsetConfig]:
    raw = _load(path)
    return HandbookConfig(**raw["handbook"]), SubsetConfig(**raw["dev_subset"])


def load_approved_sources(path: Path = DEFAULT_CORPUS_CONFIG) -> frozenset[str]:
    """Source IDs ingestion may accept (FR-ING-1, BR-7). Anything else is rejected."""
    return frozenset(_load(path)["sources"]["approved"])
