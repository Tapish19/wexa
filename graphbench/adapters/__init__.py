from __future__ import annotations

from ..models import PlatformConfig
from .base import GraphAdapter


def build_adapter(cfg: PlatformConfig) -> GraphAdapter:
    # Lazy imports keep dataset preparation/reporting usable before optional
    # database drivers are imported, while a normal `pip install -e .` installs all.
    if cfg.adapter == "bolt":
        from .bolt import BoltAdapter

        return BoltAdapter(cfg)
    if cfg.adapter == "falkordb":
        from .falkordb import FalkorAdapter

        return FalkorAdapter(cfg)
    if cfg.adapter == "arangodb":
        from .arangodb import ArangoAdapter

        return ArangoAdapter(cfg)
    raise ValueError(f"Unknown adapter type: {cfg.adapter}")


__all__ = ["GraphAdapter", "build_adapter"]
