"""Önceki KPSS tercihlerinin taban puanları → docs/data/taban.json (elle, dönemde bir çalıştırılır).

    python -m toplayici.taban

Her eski kadro, ÖSYM koduyla kendi puanına bağlanır; kurum, il, unvan ve kontenjan iki belgede de
aynı değilse hiçbir şey yazılmaz. Yeni dönem eklemek için DONEMLER'e iki sayfanın adresi yazılır.
"""
from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from pypdf import PdfReader

from toplayici.kaynaklar.osym import (ANA, DUZEYLER, OsymHatasi, _BELGE, _duz, _kucuk, getir,
                                       nitelik_kodlari, tablo_oku)

HEDEF = Path(__file__).resolve().parent.parent / "docs" / "data" / "taban.json"
_ORTAK = "-bazi-kamu-kurum-ve-kurulus"
# (dönem, puanı kullanılan sınav, kadro tabloları sayfası, puanlar sayfası) — yeniden eskiye
DONEMLER = [
    ("KPSS-2026/1", "2024 KPSS",
     f"kpss20261{_ORTAK}larinin-kadro-ve-pozisyonlarina-yerlestirme-yapmak-icin-tercih-kilavuzu-ve-tablolar",
     f"kpss-20261{_ORTAK}larin-kadro-ve-pozisyonlarina-yerlestirme-sonuclarina-iliskin-sayisal-bilgiler"),
    ("KPSS-2025/2", "2024 KPSS",
     f"kpss20252{_ORTAK}larinin-kadro-ve-pozisyonlarina-yerlestirme-yapmak-icin-tercih-kilavuzu-ve-tablolar",
     f"kpss20252{_ORTAK}larin-kadro-ve-pozisyonlarina-yerlestirme-sonuclarina-iliskin-sayisal-bilgiler"),
]
CINSIYET = {"1101", "1103"}  # erkek / kadın şartı
_PUAN = {
    "ortaogretim": r"en küçük ve en büyük puanlar \(ortaöğretim\)",
    "onlisans": r"en küçük ve en büyük puanlar \(ön ?lisans\)",
    "lisans": r"en küçük ve en büyük puanlar \(lisans\)",
}


def puan_oku(metin: str) -> dict[str, dict]:
    """Puan tablosunun düz metni → ÖSYM kodu: {ad, kontenjan, yerlesen, min, max}"""
    puanlar = {}
    for m in re.finditer(r"(?<!\d)([123]\d{8})(?!\d)(.*?)(?=(?<!\d)[123]\d{8}(?!\d)|\Z)", metin, re.S):
        govde = _duz(m[2])
        s = re.match(r"(.+?) (\d+) (\d+) (\d+)(?: -- --| (\d{2,3},\d{5}) (\d{2,3},\d{5}))(?= KPSS-\d{4}| Program Kodu|$)", govde)
        if not s or m[1] in puanlar or int(s[2]) != int(s[3]) + int(s[4]) or (int(s[3]) > 0) != bool(s[5]):
            raise OsymHatasi(f"puan satırı okunamadı: {m[1]} {govde[:120]}")
        en_az, en_cok = (float(x.replace(",", ".")) if x else None for x in (s[5], s[6]))
        if en_az is not None and not 0 < en_az <= en_cok <= 100:
            raise OsymHatasi(f"puan aralık dışı: {m[1]} {en_az} {en_cok}")
        puanlar[m[1]] = {"ad": s[1], "kontenjan": int(s[2]), "min": en_az, "max": en_cok}
    return puanlar


def bagla(kadrolar: list[dict], puanlar: dict[str, dict]) -> list[tuple[dict, dict]]:
    """Kadroyu koduyla puanına bağlar; iki belge aynı kadroyu anlatmıyorsa hata verir."""
    if {k["kod"] for k in kadrolar} != set(puanlar):
        raise OsymHatasi("kadro ve puan tablolarındaki kodlar aynı değil")
    sade = lambda s: re.sub(r"[^A-ZÇĞİÖŞÜ0-9]", "", s)  # noqa: E731 — satır bölünmesi/boşluk farkı
    for k in kadrolar:
        p = puanlar[k["kod"]]
        parca = [x.strip() for x in p["ad"].split(" / ")]
        # Kadro tablosunda uzun kurum adının sonu kesik olabilir; tam adı puan tablosu verir.
        if (len(parca) != 3 or not sade(parca[0]).startswith(sade(k["kurum"])) or parca[1] != k["il"]
                or not sade(parca[2]).endswith(sade(k["unvan"])) or p["kontenjan"] != k["adet"]):
            raise OsymHatasi(f"{k['kod']}: iki belge uyuşmuyor: {k['kurum']} / {k['il']} / {k['unvan']} / {k['adet']} ≠ {p}")
        p["kurum"] = parca[0]
    return [(k, puanlar[k["kod"]]) for k in kadrolar]


def ogrenim(nitelik: list[str], duzey: str) -> list[str]:
    return sorted(n for n in nitelik if n[0] == DUZEYLER[duzey])


def _belgeler(html: bytes, kalipler) -> dict[str, str]:
    url: dict[str, str] = {}
    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        ad = _kucuk(a.get_text(" "))
        for anahtar, kalip in kalipler:
            if anahtar not in url and re.search(kalip, ad):
                url[anahtar] = urljoin(ANA, a["href"].strip())
                break
    return url


def topla(getir_) -> dict:
    """getir_(url) → bytes"""
    donemler, kodlar, satirlar = [], [], []
    for no, (donem, sinav, tablo_sayfasi, puan_sayfasi) in enumerate(DONEMLER):
        t = _belgeler(getir_(urljoin(ANA, tablo_sayfasi)), _BELGE)
        p = _belgeler(getir_(urljoin(ANA, puan_sayfasi)), _PUAN.items())
        aciklama: dict[str, str] = {}
        kullanilan = set()
        for duzey in DUZEYLER:
            kadrolar = tablo_oku(getir_(t[f"tablo-{duzey}"]), duzey)
            metin = "\n".join(s.extract_text() for s in PdfReader(io.BytesIO(getir_(p[duzey]))).pages)
            aciklama.update(nitelik_kodlari(getir_(t[f"kod-{duzey}"]), duzey)[0])
            for k, puan in bagla(kadrolar, puan_oku(metin)):
                o = ogrenim(k["nitelik"], duzey)
                if puan["min"] is None or not o:  # kimse yerleşmemiş / öğrenim şartı kodla yazılmamış
                    continue
                kullanilan.update(o)
                cinsiyet = next((n for n in k["nitelik"] if n in CINSIYET), "")
                satirlar.append([no, duzey, k["unvan"], " ".join(o), cinsiyet, puan["kurum"], k["il"], puan["min"]])
        donemler.append({"ad": donem, "sinav": sinav})
        kodlar.append({k: aciklama[k] for k in sorted(kullanilan)})
    return {"donemler": donemler, "kodlar": kodlar, "satirlar": satirlar}


def main() -> int:
    from toplayici.calistir import _yaz
    from toplayici.http import oturum
    s = oturum()
    veri = topla(lambda url: getir(s, url).content)
    _yaz(HEDEF, json.dumps(veri, ensure_ascii=False, separators=(",", ":")))
    print(f"{len(veri['satirlar'])} eski kadro yazıldı: {HEDEF}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
