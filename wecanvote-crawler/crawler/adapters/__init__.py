"""Platform adapter registry.

Each adapter registers itself via the ADAPTER_REGISTRY dict.
auto_detect_platforms() probes HTML for all known platforms
and returns matching adapter classes.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .base import BasePlatformAdapter

ADAPTER_REGISTRY: dict[str, type["BasePlatformAdapter"]] = {}


def register_adapter(name: str):
    """Class decorator that adds an adapter to the registry."""
    def wrapper(cls):
        ADAPTER_REGISTRY[name] = cls
        return cls
    return wrapper


def auto_detect_platforms(html: str, url: str = "") -> list[type["BasePlatformAdapter"]]:
    """Probe HTML for all known platform signatures, return matching adapter classes."""
    matches = []
    for name, adapter_cls in ADAPTER_REGISTRY.items():
        if adapter_cls.detect(html, url):
            matches.append(adapter_cls)
    return matches
