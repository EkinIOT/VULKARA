from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class Ketat(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginIn(Ketat):
    nomor_hp: str = Field(min_length=6, max_length=24)
    pin: str = Field(min_length=6, max_length=12)


class KeputusanIn(Ketat):
    tindakan: str = Field(min_length=1, max_length=32)
    catatan: str = Field(min_length=1, max_length=2000)
    tampil_publik: bool = False


class ObjekIn(Ketat):
    nama: str = Field(min_length=2, max_length=120)
    jenis: str = Field(min_length=1, max_length=16)
    gunung_id: int
