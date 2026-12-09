"""İlan türü ve kısıtlaması (başlık ve kategoriye bakarak)."""
from __future__ import annotations

import re

from toplayici.model import ISKUR, Ilan

TURLER = ("memur", "sozlesmeli", "isci", "akademik", "diger", "duyuru")

# Başvuru almayan duyurular: iptal, düzeltme, sonuç. (Sınav/başvuru duyuruları değil.)
_DUYURU = re.compile(r"\bİPTAL\b|DÜZELTME|SONUÇ")
_ENGELLI = ("ENGELLİ", "EKPSS")
_ESKI_HUKUMLU = ("ESKİ HÜKÜMLÜ", "TERÖRLE MÜCADELE", "TMY")

_AKADEMIK = ("ÖĞRETİM ÜYESİ", "ÖĞRETİM ELEMANI", "ÖĞRETİM GÖREVLİSİ",
             "ARAŞTIRMA GÖREVLİSİ", "AKADEMİK")
_SOZLESMELI = ("SÖZLEŞMELİ", "4/B")
# "YARDIMCI" kökü: "YARDIMCISI" ve "YARDIMCILIĞI" ikisini de yakalar.
_MEMUR = ("MEMUR", "UZMAN YARDIMCI", "MÜFETTİŞ YARDIMCI", "DENETÇİ YARDIMCI",
          "KONTROLÖR YARDIMCI", "DENETMEN YARDIMCI", "KADRO", "KPSS")


def tr_buyuk(s: str) -> str:
    return (s or "").replace("i", "İ").replace("ı", "I").upper()


def tur_bul(ilan: Ilan) -> str:
    metin = tr_buyuk(f"{ilan.baslik} {ilan.kategori_ham}")
    if _DUYURU.search(tr_buyuk(ilan.baslik)):
        return "duyuru"
    if ilan.kaynak == ISKUR or "İŞÇİ" in metin:
        return "isci"
    if any(k in metin for k in _AKADEMIK):
        return "akademik"
    if any(k in metin for k in _SOZLESMELI):
        return "sozlesmeli"
    if any(k in metin for k in _MEMUR):
        return "memur"
    return "diger"


def kisitlama_bul(ilan: Ilan) -> str:
    """"" herkes; "engelli"; "eski_hukumlu"; "kisitli" (ikisi birden ya da bilinmeyen kısıt)."""
    if ilan.kisitlama:
        return ilan.kisitlama
    metin = tr_buyuk(f"{ilan.baslik} {ilan.kategori_ham}")
    engelli = any(k in metin for k in _ENGELLI)
    eski = any(re.search(rf"\b{k}\b", metin) for k in _ESKI_HUKUMLU)
    if engelli and eski:
        return "kisitli"
    return "engelli" if engelli else "eski_hukumlu" if eski else ""
