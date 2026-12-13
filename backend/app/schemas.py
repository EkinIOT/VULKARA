"""Validasi masukan. Bidang tak dikenal ditolak (extra='forbid')."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class _Ketat(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class MasukIn(_Ketat):
    no_hp: str = Field(min_length=8, max_length=16, pattern=r"^\+?[0-9]{8,15}$")
    pin: str = Field(min_length=6, max_length=12, pattern=r"^[0-9]{6,12}$")


class KeputusanIn(_Ketat):
    versi_id: int = Field(gt=0)
    tindakan: Literal["tidak_ada_perubahan", "dibatasi", "ditutup", "perlu_info", "tidak_terdampak"]
    catatan: str = Field(min_length=3, max_length=2000)


def _tanpa_kontrol(v: str) -> str:
    if any(ord(c) < 32 and c not in "\n\t" for c in v):
        raise ValueError("mengandung karakter kontrol")
    return v


class _LokasiObjek(_Ketat):
    """Koordinat dan sungai untuk JendelaLahar. Rentang koordinat mengikuti batas Geohazard Location Awareness."""

    lat: float | None = Field(default=None, ge=-11.5, le=6.5)
    lon: float | None = Field(default=None, ge=94.5, le=141.5)
    sungai: str = Field(default="", max_length=200)

    @field_validator("sungai")
    @classmethod
    def _sungai(cls, v: str) -> str:
        return _tanpa_kontrol(v)

    @model_validator(mode="after")
    def _berpasangan(self):
        if (self.lat is None) != (self.lon is None):
            raise ValueError("lintang dan bujur harus diisi berdua atau dikosongkan berdua")
        return self


class ObjekIn(_LokasiObjek):
    gunung_kode: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    jenis: Literal["jalur", "desa", "titik_kumpul", "jembatan", "lokasi_kerja"]
    nama: str = Field(min_length=2, max_length=200)
    keterangan: str = Field(default="", max_length=2000)

    @field_validator("nama", "keterangan")
    @classmethod
    def tanpa_karakter_kontrol(cls, v: str) -> str:
        return _tanpa_kontrol(v)


class ObjekLokasiIn(_LokasiObjek):
    pass


Tindakan = Literal["tidak_ada_perubahan", "dibatasi", "ditutup", "perlu_info", "tidak_terdampak"]


class KeputusanLaharIn(_Ketat):
    objek_id: int = Field(gt=0)
    jendela_id: int = Field(gt=0)
    tindakan: Tindakan
    catatan: str = Field(min_length=3, max_length=2000)

    @field_validator("catatan")
    @classmethod
    def _catatan(cls, v: str) -> str:
        return _tanpa_kontrol(v)


class JendelaManualIn(_Ketat):
    catatan: str = Field(min_length=3, max_length=1000)

    @field_validator("catatan")
    @classmethod
    def _catatan(cls, v: str) -> str:
        return _tanpa_kontrol(v)


class PengaturanLaharIn(_Ketat):
    adm4_hulu: str = Field(default="", max_length=20, pattern=r"^(\d{2}\.\d{2}\.\d{2}\.\d{4})?$")
    ambang_mm_3jam: float | None = Field(default=None, gt=0, le=500)
    sumber_ambang: str = Field(default="", max_length=500)
    durasi_jam: int = Field(default=24, ge=1, le=168)

    @field_validator("sumber_ambang")
    @classmethod
    def _sumber(cls, v: str) -> str:
        return _tanpa_kontrol(v)

    @model_validator(mode="after")
    def _ambang_bersumber(self):
        # Ambang hujan bukan data PVMBG; tanpa sumber yang jelas ambang tidak boleh dipakai.
        if self.ambang_mm_3jam is not None and len(self.sumber_ambang.strip()) < 3:
            raise ValueError("sumber ambang wajib diisi bila ambang hujan diisi")
        return self


class PublikIn(_Ketat):
    tampil_publik: bool
