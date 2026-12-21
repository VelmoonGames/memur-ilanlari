"""İŞKUR e-Şube açık iş ilanları, yalnız "Kamu" (kamu işçi alımları).

ASP.NET WebForms: formu alıp Kamu seçiliyken Ara postback'i yapılır, sayfalar
"Sonraki Sayfa" postback'iyle gezilir. Link, sitenin kendi paylaş linkidir.
"""
from __future__ import annotations

import re
from datetime import date

from bs4 import BeautifulSoup

from toplayici.http import getir
from toplayici.model import ISKUR, Ilan
from toplayici.tarih import tr_tarih

URL = "https://esube.iskur.gov.tr/Istihdam/AcikIsIlanAra.aspx"
# İlanın kendi paylaş linki; uiID şifreli bir kod olabilir, ilan numarasından üretilemez.
DETAY = re.compile(r"https?://(esube\.iskur\.gov\.tr/Istihdam/AcikIsIlanDetay\.aspx\?uiID=[\w%+/=-]+)")
ARA_HEDEF = "ctl04$ctlAcikIsPageCommand$CommandItem_Search"
KAMU = ("ctl04$IsyeriTuruRadios", "kamuRadio")
SAYFA_SINIRI = 30


def _t(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _link(a) -> str | None:
    m = DETAY.fullmatch((a.get("data-url") or "").strip())
    return f"https://{m.group(1)}" if m else None


def _kisitlama(tr) -> str:
    img = tr.select_one('img[id$="ctlEngelGif"]')
    src = (img.get("src") or "").lower() if img else ""
    if "eskihukumlu" in src:
        return "eski_hukumlu"
    if "engelli" in src:
        return "engelli"
    return "kisitli" if img else ""  # tanınmayan simge: yine de kısıtlı say


def parse(icerik: str, bugun: date) -> list[Ilan]:
    b = BeautifulSoup(icerik, "html.parser")
    sonuc = []
    satir = 0
    for tr in b.select("#ctl04_ctlGridAcikIslerListeDetail tr"):
        a = tr.select_one("a.share-toggle[data-ilanno]")
        if not a:
            continue
        satir += 1
        isveren_tur = tr.select_one('span[id$="ctlIsverenTurDL"]')
        if not isveren_tur or _t(isveren_tur.get_text()) != "Kamu":
            continue  # Kamu filtresi tutmadıysa özel sektör ilanı listeye girmesin
        no = _t(a["data-ilanno"])
        if not no.isdigit():
            continue
        yer = _t(a.get("data-il"))  # "İl Geneli Başvuru (BURDUR / BURDUR MERKEZ)"
        yer = re.sub(r"\(\s*", "(", re.sub(r"\s*\)", ")", yer))
        m = re.search(r"\(([^/()]+)", yer)
        tur = " / ".join(_t(tr.select_one(f'span[id$="{k}"]').get_text())
                         for k in ("ctlIsverenTurDL", "ctlCalismaPeriyotDL", "ctlCalismaSekliDL")
                         if tr.select_one(f'span[id$="{k}"]'))
        kurum = tr.select_one('span[id$="ctlIsverenDL"]')
        adet = _t(a.get("data-acikissayi"))
        sontarih = _t(a.get("data-sontarih"))
        link = _link(a)
        sonuc.append(Ilan(
            kaynak=ISKUR, kaynak_id=no, kurum=_t(kurum.get_text()) if kurum else "",
            baslik=_t(a.get("data-meslekler")), link=link or URL, link_kalici=link is not None,
            sehir=_t(m.group(1)) if m else None, bitis=tr_tarih(sontarih, bugun),
            tarih_ham=sontarih, adet=int(adet) if adet.isdigit() else None,
            kategori_ham=" · ".join(x for x in (tur, yer) if x), kisitlama=_kisitlama(tr),
        ))
    if satir and not sonuc:
        raise ValueError("İŞKUR sonuçlarında hiç Kamu ilanı yok: Kamu filtresi çalışmamış olabilir")
    return sonuc


def sonraki_hedef(icerik: str) -> str | None:
    a = BeautifulSoup(icerik, "html.parser").select_one("#ctl04_ctlDataPagerDetay_btnNext")
    m = re.search(r"__doPostBack\('([^']+)'", (a.get("href") or "") if a else "")
    return m.group(1) if m else None


def _form(icerik: str) -> dict[str, str]:
    """Tarayıcının göndereceği form alanları (FormData ile aynı kurallar)."""
    b = BeautifulSoup(icerik, "html.parser")
    d: dict[str, str] = {}
    for i in b.select("form input[name]"):
        t = (i.get("type") or "text").lower()
        if t in ("submit", "button", "image") or i.has_attr("disabled"):
            continue
        if t in ("radio", "checkbox"):
            if i.has_attr("checked"):
                d[i["name"]] = i.get("value", "on")
            continue
        d[i["name"]] = i.get("value", "")
    for i in b.select("form textarea[name]"):
        d[i["name"]] = i.get_text()
    for s in b.select("form select[name]"):
        if s.has_attr("disabled"):
            continue
        o = s.select_one("option[selected]") or s.select_one("option")
        d[s["name"]] = o.get("value", "") if o else ""
    return d


def _postback(s, onceki: str, hedef: str) -> str:
    d = _form(onceki)
    d[KAMU[0]] = KAMU[1]
    d["__EVENTTARGET"], d["__EVENTARGUMENT"] = hedef, ""
    return getir(s, URL, method="POST", data=d).text


def topla(s, bugun: date) -> list[Ilan]:
    sayfa = _postback(s, getir(s, URL).text, ARA_HEDEF)
    ilanlar = parse(sayfa, bugun)
    for _ in range(SAYFA_SINIRI - 1):
        hedef = sonraki_hedef(sayfa)
        if not hedef:
            break
        sayfa = _postback(s, sayfa, hedef)
        ilanlar += parse(sayfa, bugun)
    tekil = {i.kaynak_id: i for i in ilanlar}
    return list(tekil.values())
