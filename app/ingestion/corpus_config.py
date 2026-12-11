"""Load the corpus definition from config/corpus.toml (config-driven, versioned in git)."""

import tomllib
from pathlib import Path

from app.ingestion.sources.gitlab_handbook import HandbookConfig, SubsetConfig

DEFAULT_CORPUS_CONFIG = Path("config/corpus.toml")


def load_corpus_config(path: Path = DEFAULT_CORPUS_CONFIG) -> tuple[HandbookConfig, SubsetConfig]:
    with path.open("rb") as f:
        raw = tomllib.load(f)
    return HandbookConfig(**raw["handbook"]), SubsetConfig(**raw["dev_subset"])
