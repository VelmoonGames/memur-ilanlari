"""İlan türü: isci / akademik / sozlesmeli / memur / diger (başlık ve kategoriye bakarak)."""
from __future__ import annotations

from toplayici.model import ISKUR, Ilan

TURLER = ("memur", "sozlesmeli", "isci", "akademik", "diger")

_AKADEMIK = ("ÖĞRETİM ÜYESİ", "ÖĞRETİM ELEMANI", "ÖĞRETİM GÖREVLİSİ",
             "ARAŞTIRMA GÖREVLİSİ", "AKADEMİK")
_SOZLESMELI = ("SÖZLEŞMELİ", "4/B")
_MEMUR = ("MEMUR", "UZMAN YARDIMCISI", "MÜFETTİŞ YARDIMCISI", "DENETÇİ YARDIMCISI",
          "KONTROLÖR YARDIMCISI", "DENETMEN YARDIMCISI", "KADRO", "KPSS")


def tr_buyuk(s: str) -> str:
    return (s or "").replace("i", "İ").replace("ı", "I").upper()


def tur_bul(ilan: Ilan) -> str:
    metin = tr_buyuk(f"{ilan.baslik} {ilan.kategori_ham}")
    if ilan.kaynak == ISKUR or "İŞÇİ" in metin:
        return "isci"
    if any(k in metin for k in _AKADEMIK):
        return "akademik"
    if any(k in metin for k in _SOZLESMELI):
        return "sozlesmeli"
    if any(k in metin for k in _MEMUR):
        return "memur"
    return "diger"
