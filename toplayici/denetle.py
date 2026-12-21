"""Doğruluk denetimi: yayımlanan her ilanı kaynağın ham cevabıyla, ayrıştırıcıyı kullanmadan
karşılaştırır (tarih, link, ilanın kaynakta gerçekten var olması).

    python -m toplayici.denetle
"""
from __future__ import annotations

import html
import json
import re
import sys
from datetime import date

from bs4 import BeautifulSoup

from toplayici.model import ISKUR, KAMUILAN, KARIYER

AY = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
      "Eylül", "Ekim", "Kasım", "Aralık"]


ORNEK_LINK = 8


def _ad(k: dict) -> str:
    return f"{k['kurum']} / {k['baslik']}"


def kontrol_kamuilan(kayitlar: list[dict], ham_html: str) -> list[str]:
    metin = re.sub(r"\s+", " ", BeautifulSoup(ham_html, "html.parser").get_text(" "))
    sorunlar = []
    for k in kayitlar:
        if not k.get("bitis"):
            continue
        b = date.fromisoformat(k["bitis"])
        desen = (re.escape(k["kurum"]) + r"\s*" + re.escape(k["baslik"])
                 + r"\s*\(?\s*\d{1,2} \w+\s*-\s*" + f"{b.day} {AY[b.month]}" + r"\b")
        if not re.search(desen, metin):
            sorunlar.append(f"kamuilan: {_ad(k)} → kaynakta bu kurum/başlık/bitiş ({b}) birlikte yok")
    return sorunlar


def kontrol_kariyer(kayitlar: list[dict], ham_json: str) -> list[str]:
    kaynak = {x["guid"]: x for x in json.loads(ham_json).get("searchIlan") or []}
    sorunlar = []
    for k in kayitlar:
        x = kaynak.get(k["kaynak_id"])
        if not x:
            sorunlar.append(f"kariyer: {_ad(k)} → kaynakta yok")
            continue
        beklenen = (f"https://kariyerkapisi.gov.tr/IlanDetay?i={x['guid']}" if x.get("ilanTipi") == 1
                    else (x.get("basvuruLinki") or "").strip())
        if k["link"] != beklenen:
            sorunlar.append(f"kariyer: {_ad(k)} → link {k['link']} ≠ {beklenen}")
        if (k.get("bitis") or "") != (x.get("bitTarih") or "")[:10]:
            sorunlar.append(f"kariyer: {_ad(k)} → bitiş {k.get('bitis')} ≠ {x.get('bitTarih')}")
    return sorunlar


def kontrol_iskur(kayitlar: list[dict], ham_html: str) -> list[str]:
    sorunlar = []
    for k in kayitlar:
        no = k["kaynak_id"]
        m = re.search(r"<a [^>]*data-ilanno=[\"']" + re.escape(no) + r"[\"'][^>]*>", ham_html)
        if not m:
            sorunlar.append(f"iskur: {_ad(k)} ({no}) → kaynakta yok")
            continue
        etiket = m.group(0)
        son = re.search(r"data-sontarih=[\"']([^\"']*)[\"']", etiket)
        beklenen = date.fromisoformat(k["bitis"]).strftime("%d.%m.%Y") if k.get("bitis") else ""
        if not son or son.group(1).strip() != beklenen:
            sorunlar.append(f"iskur: {_ad(k)} ({no}) → bitiş {beklenen} ≠ {son and son.group(1)}")
        url = re.search(r"data-url=[\"']([^\"']*)[\"']", etiket)
        beklenen_link = re.sub(r"^http:", "https:", html.unescape(url.group(1)).strip()) if url else ""
        if k["link"] != beklenen_link:
            sorunlar.append(f"iskur: {_ad(k)} ({no}) → link {k['link']} ≠ {beklenen_link}")
    return sorunlar


def kontrol_iskur_sayfa(k: dict, metin: str) -> list[str]:
    """Linkin açtığı sayfada ilanın mesleği yazıyor mu? (İlan no giriş yapmadan görünmüyor.)"""
    duz = re.sub(r"\s+", " ", BeautifulSoup(metin, "html.parser").get_text(" "))
    return [] if k["baslik"] in duz else [f"iskur: {_ad(k)} → {k['link']} başka bir sayfa açıyor"]


def kontrol_birlesik(veri: dict) -> list[str]:
    """Yayımlanan (birleşik) her kaydın tarih ve linkleri, kaynağın ham kaydıyla aynı mı?"""
    ham = {f"{d['kaynak']}:{d['kaynak_id']}": d for liste in veri["ham"].values() for d in liste}
    sorunlar = []
    for i in veri["ilanlar"]:
        for k in i["kaynaklar"]:
            h = ham.get(k["anahtar"])
            if not h:
                sorunlar.append(f"birleşik: {_ad(i)} → {k['anahtar']} ham veride yok")
                continue
            if h["link"] != k["link"]:
                sorunlar.append(f"birleşik: {_ad(i)} → {k['anahtar']} linki değişmiş")
            if h.get("bitis") != i.get("bitis"):
                sorunlar.append(f"birleşik: {_ad(i)} → {k['anahtar']} bitişi farklı "
                                f"({h.get('bitis')} ≠ {i.get('bitis')})")
    return sorunlar


def main() -> int:
    from toplayici.calistir import VERI
    from toplayici.http import getir, oturum
    from toplayici.kaynaklar import iskur, kamuilan, kariyer

    veri = json.loads(VERI.read_text(encoding="utf-8"))
    s = oturum()
    sorunlar = kontrol_birlesik(veri)

    r = getir(s, kariyer.API, method="POST",
              json={"krM_ID": 0, "searchText": "", "il": "0", "ilanTuru": "0"},
              headers={"Origin": "https://kariyerkapisi.gov.tr",
                       "Referer": "https://kariyerkapisi.gov.tr/isealim"})
    sorunlar += kontrol_kariyer(veri["ham"].get(KARIYER, []), r.text)
    sorunlar += kontrol_kamuilan(veri["ham"].get(KAMUILAN, []), getir(s, kamuilan.ANA).text)

    sayfa = iskur._postback(s, getir(s, iskur.URL).text, iskur.ARA_HEDEF)
    hepsi = sayfa
    for _ in range(iskur.SAYFA_SINIRI - 1):
        hedef = iskur.sonraki_hedef(sayfa)
        if not hedef:
            break
        sayfa = iskur._postback(s, sayfa, hedef)
        hepsi += sayfa
    sorunlar += kontrol_iskur(veri["ham"].get(ISKUR, []), hepsi)
    # Farklı mesleklerden birkaç linki oturum açmamış biri gibi gerçekten aç.
    ornek = list({k["baslik"]: k for k in veri["ham"].get(ISKUR, [])}.values())[:ORNEK_LINK]
    for k in ornek:
        try:
            sorunlar += kontrol_iskur_sayfa(k, getir(oturum(), k["link"]).text)
        except Exception as e:  # noqa: BLE001
            sorunlar.append(f"iskur: {_ad(k)} → link açılmadı: {e}")

    toplam = sum(len(v) for v in veri["ham"].values())
    print(f"Denetlenen: {len(veri['ilanlar'])} yayımlanan kayıt, {toplam} kaynak kaydı")
    for x in sorunlar:
        print("  SORUN:", x)
    print("Sorun yok." if not sorunlar else f"{len(sorunlar)} sorun.")
    return 1 if sorunlar else 0


if __name__ == "__main__":
    sys.exit(main())
