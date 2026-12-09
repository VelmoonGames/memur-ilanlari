"""Tüm kaynakların ortak ilan yapısı."""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from datetime import date

KAMUILAN = "kamuilan"
KARIYER = "kariyerkapisi"
ISKUR = "iskur"
ILANGOV = "ilangov"

_TARIH_ALANLARI = ("baslangic", "bitis")


@dataclass
class Ilan:
    kaynak: str
    kaynak_id: str
    kurum: str
    baslik: str
    link: str
    sehir: str | None = None
    baslangic: date | None = None
    bitis: date | None = None
    tarih_ham: str = ""
    adet: int | None = None
    kategori_ham: str = ""
    # False: link ilanın kendisine değil kaynağın ana sayfasına gider
    # (kamuilan'ın ilan linkleri oturuma bağlı, sonradan açılmıyor).
    link_kalici: bool = True
    # "" herkes; "engelli" yalnız engelliler; "eski_hukumlu" yalnız eski hükümlü/TMY.
    kisitlama: str = ""

    @property
    def anahtar(self) -> str:
        return f"{self.kaynak}:{self.kaynak_id}"

    def to_dict(self) -> dict:
        d = asdict(self)
        for k in _TARIH_ALANLARI:
            d[k] = d[k].isoformat() if d[k] else None
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Ilan":
        bilinen = {f.name for f in fields(cls)}
        v = {k: d[k] for k in bilinen if k in d}
        for k in _TARIH_ALANLARI:
            if v.get(k):
                v[k] = date.fromisoformat(v[k])
        return cls(**v)
