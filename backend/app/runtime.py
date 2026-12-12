"""Objek yang hidup selama proses berjalan: pengaturan dan klien sumber data."""
from __future__ import annotations

from dataclasses import dataclass

from .config import Settings
from .magma.client import MagmaClient


@dataclass
class Runtime:
    settings: Settings
    client: MagmaClient


_rt: Runtime | None = None


def set_runtime(rt: Runtime) -> None:
    global _rt
    _rt = rt


def rt() -> Runtime:
    assert _rt is not None, "runtime belum diinisialisasi"
    return _rt
