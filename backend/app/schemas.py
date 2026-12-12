"""Validasi masukan. Bidang tak dikenal ditolak (extra='forbid')."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class _Ketat(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class MasukIn(_Ketat):
    no_hp: str = Field(min_length=8, max_length=16, pattern=r"^\+?[0-9]{8,15}$")
    pin: str = Field(min_length=6, max_length=12, pattern=r"^[0-9]{6,12}$")


class KeputusanIn(_Ketat):
    versi_id: int = Field(gt=0)
    tindakan: Literal["tidak_ada_perubahan", "dibatasi", "ditutup", "perlu_info", "tidak_terdampak"]
    catatan: str = Field(min_length=3, max_length=2000)


class ObjekIn(_Ketat):
    gunung_kode: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    jenis: Literal["jalur", "desa", "titik_kumpul"]
    nama: str = Field(min_length=2, max_length=200)
    keterangan: str = Field(default="", max_length=2000)

    @field_validator("nama", "keterangan")
    @classmethod
    def tanpa_karakter_kontrol(cls, v: str) -> str:
        if any(ord(c) < 32 and c not in "\n\t" for c in v):
            raise ValueError("mengandung karakter kontrol")
        return v


class PublikIn(_Ketat):
    tampil_publik: bool
