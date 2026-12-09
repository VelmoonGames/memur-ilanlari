"""Kariyer Kapısı (kariyerkapisi.gov.tr/isealim).

Sayfa ilanları kendi içinden bu herkese açık uç noktadan çeker; aynısını kullanıyoruz.
Linki site nasıl kuruyorsa öyle: başvurulu ilan → IlanDetay?i=<guid>, duyuru → basvuruLinki.
"""
from __future__ import annotations

import json
from datetime import date

from toplayici.http import getir
from toplayici.model import KARIYER, Ilan
from toplayici.tarih import tr_tarih

API = "https://api.kariyerkapisi.gov.tr/api/ilan/GetIseAlimPage"
SITE = "https://kariyerkapisi.gov.tr/"
BASVURULU = 1  # sitenin iko.var.ilanTypes.withApplication değeri
# İş ilanı olmayan türler (ör. mevcut personeli yurt dışı eğitime gönderme duyurusu).
ALINMAYAN_TURLER = {"Yurt Dışı Eğitim İlanları"}


def _baslik(kurum: str, baslik: str) -> str:
    baslik = (baslik or "").strip()
    onek = f"{kurum} - "
    return baslik[len(onek):].strip() if kurum and baslik.startswith(onek) else baslik


def parse(icerik: str, bugun: date) -> list[Ilan]:
    veri = json.loads(icerik)
    sonuc = []
    for x in veri.get("searchIlan") or []:
        if (x.get("ilanTuru") or "").strip() in ALINMAYAN_TURLER:
            continue
        bitis = tr_tarih(x.get("bitTarih") or "", bugun)
        if bitis and bitis < bugun:  # site de bitiş gününden sonra göstermiyor
            continue
        if x.get("ilanTipi") == BASVURULU:
            link = f"{SITE}IlanDetay?i={x['guid']}"
        else:
            link = (x.get("basvuruLinki") or "").strip()
        if not link.startswith("http"):
            continue  # linki olmayan ilanı göstermeyiz
        kurum = (x.get("kurumAdi") or "").strip()
        sonuc.append(Ilan(
            kaynak=KARIYER, kaynak_id=x["guid"], kurum=kurum,
            baslik=_baslik(kurum, x.get("ilanBaslik")), link=link,
            baslangic=tr_tarih(x.get("basTarih") or "", bugun), bitis=bitis,
            tarih_ham=x.get("bitTarih") or "", kategori_ham=x.get("ilanTuru") or "",
        ))
    return sonuc


def topla(s, bugun: date) -> list[Ilan]:
    govde = {"krM_ID": 0, "searchText": "", "il": "0", "ilanTuru": "0"}
    r = getir(s, API, method="POST", json=govde,
              headers={"Origin": SITE.rstrip("/"), "Referer": SITE + "isealim"})
    return parse(r.text, bugun)
