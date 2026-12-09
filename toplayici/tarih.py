"""Türkçe tarih metinlerini okur. Okuyamadığını uydurmaz: None döner."""
from __future__ import annotations

import re
from datetime import date

AYLAR = {
    "ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6,
    "temmuz": 7, "ağustos": 8, "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12,
}

_NOKTALI = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b")
_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})")
_AYLI = re.compile(r"\b(\d{1,2})\s+([a-zçğıöşü]+)(?:\s+(\d{4}))?")


def _kucuk(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower()


def _gecerli(y: int, a: int, g: int) -> date | None:
    try:
        return date(y, a, g)
    except ValueError:
        return None


def _ayli_bul(metin: str):
    """(gün, ay, yıl|None) üçlülerini sırayla döner; ay adı tanınmayanları atlar."""
    for m in _AYLI.finditer(_kucuk(metin)):
        ay = AYLAR.get(m.group(2))
        if ay:
            yield int(m.group(1)), ay, (int(m.group(3)) if m.group(3) else None)


def _yil_tahmin(gun: int, ay: int, bugun: date) -> date | None:
    """Yılsız tarihe bugüne en yakın düşen yılı verir (geçen yıl / bu yıl / gelecek yıl)."""
    adaylar = [t for y in (bugun.year - 1, bugun.year, bugun.year + 1)
               if (t := _gecerli(y, ay, gun))]
    return min(adaylar, key=lambda t: abs((t - bugun).days), default=None)


def tr_tarih(metin: str, bugun: date) -> date | None:
    if not metin:
        return None
    if m := _ISO.search(metin):
        return _gecerli(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    if m := _NOKTALI.search(metin):
        return _gecerli(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    for gun, ay, yil in _ayli_bul(metin):
        return _gecerli(yil, ay, gun) if yil else _yil_tahmin(gun, ay, bugun)
    return None


def tr_aralik(metin: str, bugun: date) -> tuple[date | None, date | None]:
    parcalar = list(_ayli_bul(metin or ""))
    if len(parcalar) != 2:
        return None, None
    (g1, a1, y1), (g2, a2, y2) = parcalar
    bas = _gecerli(y1, a1, g1) if y1 else _yil_tahmin(g1, a1, bugun)
    if bas is None:
        return None, None
    if y2:
        bit = _gecerli(y2, a2, g2)
    else:
        bit = _gecerli(bas.year, a2, g2)
        if bit and bit < bas:
            bit = _gecerli(bas.year + 1, a2, g2)
    return bas, bit
