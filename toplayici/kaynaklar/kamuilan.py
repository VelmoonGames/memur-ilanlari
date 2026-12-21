"""kamuilan.sbb.gov.tr ana sayfası.

Sitenin ilan linkleri (ilanDetay.aspx?kod=...) oturuma bağlıdır; başka bir tarayıcıda
açılınca 404 verir. Bu yüzden ilanlar sitenin ana sayfasına bağlanır (link_kalici=False).
"""
from __future__ import annotations

import hashlib
import re
from datetime import date

from bs4 import BeautifulSoup

from toplayici.http import getir
from toplayici.model import KAMUILAN, Ilan
from toplayici.tarih import tr_aralik

ANA = "https://kamuilan.sbb.gov.tr/"
_ADET = re.compile(r"^\s*(\d+)\b")


def _temiz(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _kayit(a) -> tuple[str, str, str] | None:
    if a.select_one(".black"):  # manşet kartı
        k, b, t = (a.select_one(c) for c in (".black", ".patrol", ".h5date"))
        if not (k and b and t):
            return None
        return _temiz(k.get_text()), _temiz(b.get_text()), _temiz(t.get_text())
    k, p2 = a.select_one(".alt_p1"), a.select_one(".alt_p2")  # zaman tüneli
    if not (k and p2):
        return None
    em = p2.find("em")
    tarih = _temiz(em.get_text()).strip("() ").strip() if em else ""
    baslik = _temiz("".join(p2.find_all(string=True, recursive=False)))
    return _temiz(k.get_text()), baslik, tarih


def _kid(kurum: str, baslik: str, tarih_ham: str) -> str:
    return hashlib.sha1(f"{kurum}|{baslik}|{tarih_ham}".encode()).hexdigest()[:12]


def ayrinti_yollari(icerik: str) -> dict[str, str]:
    """{kaynak_id: ilanDetay.aspx?kod=...} — yollar yalnız sayfayı alan oturumda çalışır."""
    yollar = {}
    for a in BeautifulSoup(icerik, "html.parser").select('a[href^="ilanDetay"]'):
        k = _kayit(a)
        if k:
            yollar.setdefault(_kid(*k), a["href"])
    return yollar


def parse(icerik: str, bugun: date) -> list[Ilan]:
    b = BeautifulSoup(icerik, "html.parser")
    gorulen: dict[str, Ilan] = {}
    for a in b.select('a[href^="ilanDetay"]'):
        k = _kayit(a)
        if not k or not k[0] or not k[1]:
            continue
        kurum, baslik, tarih_ham = k
        kid = _kid(*k)
        if kid in gorulen:
            continue
        bas, bit = tr_aralik(tarih_ham, bugun)
        m = _ADET.match(baslik)
        gorulen[kid] = Ilan(kaynak=KAMUILAN, kaynak_id=kid, kurum=kurum, baslik=baslik,
                            link=ANA, baslangic=bas, bitis=bit, tarih_ham=tarih_ham,
                            adet=int(m.group(1)) if m else None, link_kalici=False)
    return list(gorulen.values())


def topla(s, bugun: date) -> list[Ilan]:
    return parse(getir(s, ANA).text, bugun)
