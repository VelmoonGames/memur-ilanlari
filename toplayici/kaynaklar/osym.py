"""ÖSYM KPSS tercih kadroları: ana sayfadaki tercih duyurusu + herkese açık PDF tablolar.

Aday İşlemleri Sistemi'ne (AİS) girilmez; yalnız osym.gov.tr'de yayımlanan belgeler okunur.
Tablolar çizgilerinden hücre hücre ayrılır. Tek bir satır bile beklenen kalıba uymazsa
hata verilir: yanlış kadro göstermektense eski veri korunur.
"""
from __future__ import annotations

import io
import re
import time
from datetime import datetime

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from toplayici import http
from toplayici.http import TEKRAR_BEKLEME_SN

ANA = "https://www.osym.gov.tr/"
AIS = "https://ais.osym.gov.tr/"
SURUM = 1  # okuma biçimi değişince artır: belgeler aynı kalsa da yeniden okunur

DUZEYLER = {"ortaogretim": "2", "onlisans": "3", "lisans": "4"}  # öğrenim kodunun ilk hanesi
KADRO_HANE = {"ortaogretim": "1", "onlisans": "2", "lisans": "3"}  # ÖSYM kadro kodunun ilk hanesi
# Belge adından tanınanlar. Sıra önemli: "ön lisans" adında "lisans" da geçer.
_BELGE = [
    ("kilavuz", r"^genel bilgiler"),
    ("ozel", r"^özel koşullar"),
    ("tablo-ortaogretim", r"^tablo.*ortaöğretim mezun"),
    ("tablo-onlisans", r"^tablo.*ön ?lisans mezun"),
    ("tablo-lisans", r"^tablo.*lisans mezun"),
    ("kod-ortaogretim", r"^ortaöğretim mezun.*nitelik"),
    ("kod-onlisans", r"^ön ?lisans mezun.*nitelik"),
    ("kod-lisans", r"^lisans mezun.*nitelik"),
    ("bolum-ortaogretim", r"^mezun olunan ortaöğretim"),
    ("bolum-onlisans", r"^mezun olunan ön ?lisans"),
    ("bolum-lisans", r"^mezun olunan lisans"),
]
_SUTUN = {
    "ÖSYM KODU": "kod", "KURUM ADI": "kurum", "İSTİHDAM ŞEKLİ": "istihdam",
    "KADRO-ÜNVANI": "unvan", "KADRO-ÜNVAN": "unvan", "İL": "il", "İLÇE": "ilce", "BİRİM ADI": "birim",
    "TEŞKİLAT": "teskilat", "HİZMET SINIFI": "sinif", "SINIFI": "sinif", "DERECE": "derece", "ADET": "adet",
}
_ZORUNLU = {"kod", "kurum", "istihdam", "unvan", "il", "adet"}
ISTIHDAM = re.compile(r"MEMUR|(?:[A-ZÇĞİÖŞÜ/0-9().]+ )?SÖZLEŞMELİ PERSONEL|(?:SÜREKLİ )?İŞÇİ")
ILLER = set("""ADANA ADIYAMAN AFYONKARAHİSAR AĞRI AKSARAY AMASYA ANKARA ANTALYA ARDAHAN ARTVİN AYDIN
BALIKESİR BARTIN BATMAN BAYBURT BİLECİK BİNGÖL BİTLİS BOLU BURDUR BURSA ÇANAKKALE ÇANKIRI ÇORUM
DENİZLİ DİYARBAKIR DÜZCE EDİRNE ELAZIĞ ERZİNCAN ERZURUM ESKİŞEHİR GAZİANTEP GİRESUN GÜMÜŞHANE
HAKKARİ HATAY IĞDIR ISPARTA İSTANBUL İZMİR KAHRAMANMARAŞ KARABÜK KARAMAN KARS KASTAMONU KAYSERİ
KIRIKKALE KIRKLARELİ KIRŞEHİR KİLİS KOCAELİ KONYA KÜTAHYA MALATYA MANİSA MARDİN MERSİN MUĞLA MUŞ
NEVŞEHİR NİĞDE ORDU OSMANİYE RİZE SAKARYA SAMSUN SİİRT SİNOP SİVAS ŞANLIURFA ŞIRNAK TEKİRDAĞ TOKAT
TRABZON TUNCELİ UŞAK VAN YALOVA YOZGAT ZONGULDAK""".split())


def getir(s: requests.Session, url: str, method: str = "GET", **kw) -> requests.Response:
    """Her istek yeni bağlantıyla: belge sunucusu açık kalan bağlantıdaki ikinci isteği kesiyor."""
    return http.getir(s, url, method, headers={"Connection": "close"}, **kw)


class OsymHatasi(Exception):
    """Belge beklenen kalıba uymuyor; veri kullanılmamalı."""


def _duz(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _kucuk(s: str) -> str:
    return _duz(s).replace("I", "ı").replace("İ", "i").lower()


def _tarih(gun: str, saat: str) -> str:
    return datetime.strptime(f"{gun} {saat}", "%d.%m.%Y %H:%M").strftime("%Y-%m-%dT%H:%M")


def tercih_bul(html: bytes | str) -> dict | None:
    """Ana sayfadaki KPSS tercih bloğu; yoksa None (tercih dönemi dışında olağan)."""
    b = BeautifulSoup(html, "html.parser")
    for liste in b.select(".dokumanList"):
        satir = liste.parent
        baslik = satir.find("h4") if satir else None
        m = re.match(r"KPSS-(\d{4})[-/](\d)", _duz(baslik.get_text(" ")).lstrip(". ")) if baslik else None
        if not m:
            continue
        belgeler = {}
        for a in liste.select("a[href]"):
            ad = _kucuk(a.get_text(" "))
            for anahtar, kalip in _BELGE:
                if anahtar not in belgeler and re.search(kalip, ad):
                    belgeler[anahtar] = a["href"].strip()
                    break
        if not any(k.startswith("tablo-") for k in belgeler):
            continue
        t = re.search(r"Tercih Tarihleri:\s*(\S+)\s+(\d\d:\d\d)\s*-\s*(\S+)\s+(\d\d:\d\d)",
                      _duz(satir.get_text(" ")))
        if not t:
            raise OsymHatasi("tercih tarihleri okunamadı")
        eksik = [k for k, _ in _BELGE if k not in belgeler]
        if eksik:
            raise OsymHatasi(f"belge bulunamadı: {', '.join(eksik)}")
        return {"donem": f"KPSS-{m[1]}/{m[2]}", "baslangic": _tarih(t[1], t[2]),
                "bitis": _tarih(t[3], t[4]), "belgeler": belgeler}
    return None


def _birlestir_yakin(degerler: list[float]) -> list[float]:
    son: list[float] = []
    for d in sorted(degerler):
        if not son or d - son[-1] > 2:
            son.append(d)
    return son


def sayfa_satirlari(sayfa) -> list[list[str]]:
    """Sayfadaki tabloyu çizgilerine göre hücrelere ayırır (yukarıdan aşağıya)."""
    dikey, yatay, parcalar = [], [], []
    durum = {"re": [], "nokta": None}

    def islem(op, a, cm, tm):
        def nokta(x, y):
            return x * cm[0] + cm[4], y * cm[3] + cm[5]
        if op == b"re":
            x, y, g, y2 = (float(v) for v in a)
            durum["re"].append((*nokta(x, y), g * cm[0], y2 * cm[3]))
        elif op in (b"f", b"f*"):
            for x, y, g, yuk in durum["re"]:
                if abs(g) < 2 < abs(yuk):
                    dikey.append((x, y, y + yuk))
                elif abs(yuk) < 2 < abs(g):
                    yatay.append(y)
            durum["re"] = []
        elif op in (b"n", b"S"):
            durum["re"] = []
        elif op == b"m":
            durum["nokta"] = nokta(float(a[0]), float(a[1]))
        elif op == b"l" and durum["nokta"]:
            (x1, y1), (x2, y2) = durum["nokta"], nokta(float(a[0]), float(a[1]))
            if abs(x1 - x2) < 1 < abs(y1 - y2):
                dikey.append((x1, min(y1, y2), max(y1, y2)))
            elif abs(y1 - y2) < 1 < abs(x1 - x2):
                yatay.append(y1)

    def yazi(t, cm, tm, *_):
        if t.strip():
            parcalar.append((tm[4] * cm[0] + cm[4], tm[5] * cm[3] + cm[5], t))

    sayfa.extract_text(visitor_operand_before=islem, visitor_text=yazi)
    xler = _birlestir_yakin([x for x, *_ in dikey])
    yler = _birlestir_yakin(yatay)
    hucre: dict[tuple[int, int], list] = {}
    for x, y, t in parcalar:
        s = sum(1 for v in xler if v <= x + 1) - 1
        r = sum(1 for v in yler if v <= y + 1) - 1
        if 0 <= s < len(xler) - 1 and 0 <= r < len(yler) - 1:
            hucre.setdefault((r, s), []).append((-y, x, t))
    satirlar = []
    for r in range(len(yler) - 2, -1, -1):
        # Boşlukla birleştirilmez: PDF, kelime ortasından bölünen satırın sonuna boşluk koymaz.
        satirlar.append([_duz("".join(t for *_, t in sorted(hucre.get((r, s), []))))
                         for s in range(len(xler) - 1)])
    return [s for s in satirlar if any(s)]


def _ilce(s: str) -> str:
    """Dar sütunda ortadan bölünmüş tek kelimelik adı onarır: "ŞEREFLİKOÇHİSA R"."""
    return re.sub(r"(?<=\S{10}) (?=\S{1,4}$)", "", s)


def _kadro(h: dict, nitelikler: list[str], duzey: str) -> dict:
    il = h["il"]
    sorun = None
    if not re.fullmatch(KADRO_HANE[duzey] + r"\d{8}", h["kod"]):
        sorun = "ÖSYM kodu"
    elif not h["kurum"] or not h["unvan"]:
        sorun = "kurum/unvan"
    elif not ISTIHDAM.fullmatch(h["istihdam"]):
        sorun = f"istihdam şekli {h['istihdam']!r}"
    elif il not in ILLER:
        sorun = f"il {il!r}"
    elif not re.fullmatch(r"[1-9]\d{0,3}", h["adet"]):
        sorun = f"adet {h['adet']!r}"
    elif not nitelikler or not all(re.fullmatch(r"\d{4}", n) for n in nitelikler):
        sorun = f"nitelik kodları {nitelikler}"
    if sorun:
        raise OsymHatasi(f"{duzey} tablosu, {h['kod']}: {sorun} beklenmedik")
    return {
        "kod": h["kod"], "duzey": duzey, "kurum": h["kurum"], "unvan": h["unvan"],
        "istihdam": h["istihdam"], "il": il, "ilce": _ilce(h.get("ilce", "")),
        "birim": h.get("birim", "").strip("- "), "teskilat": h.get("teskilat", ""),
        "sinif": h.get("sinif", ""), "derece": h.get("derece", ""), "adet": int(h["adet"]),
        "nitelik": nitelikler,
    }


def tablo_oku(pdf: bytes, duzey: str) -> list[dict]:
    kadrolar, gorulen = [], set()
    for no, sayfa in enumerate(PdfReader(io.BytesIO(pdf)).pages, 1):
        satirlar = sayfa_satirlari(sayfa)
        bas = next((i for i, s in enumerate(satirlar) if s[0] == "ÖSYM KODU"), None)
        if bas is None:
            raise OsymHatasi(f"{duzey} tablosu, sayfa {no}: sütun başlıkları bulunamadı")
        basliklar = satirlar[bas]
        adlar = [_SUTUN.get(b) for b in basliklar]
        nitler = [i for i, b in enumerate(basliklar) if re.fullmatch(r"(?:Nit ?)?\d{1,2}", b)]
        if not _ZORUNLU <= set(adlar) or not nitler:
            raise OsymHatasi(f"{duzey} tablosu, sayfa {no}: sütunlar değişmiş: {basliklar}")
        for s in satirlar[bas + 1:]:
            h = {ad: s[i] for i, ad in enumerate(adlar) if ad}
            k = _kadro(h, [s[i] for i in nitler if s[i]], duzey)
            if k["kod"] in gorulen:
                raise OsymHatasi(f"{duzey} tablosu: {k['kod']} iki kez geçiyor")
            gorulen.add(k["kod"])
            kadrolar.append(k)
        # Çizgi dışında kalmış satır olmasın: sayfadaki her ÖSYM kodu okunmuş olmalı.
        metin = set(re.findall(r"(?<!\d)[123]\d{8}(?!\d)", sayfa.extract_text()))
        if metin - gorulen:
            raise OsymHatasi(f"{duzey} tablosu, sayfa {no}: okunamayan satır {sorted(metin - gorulen)[:3]}")
    if not kadrolar:
        raise OsymHatasi(f"{duzey} tablosu boş")
    return kadrolar


def ozel_kosullar(pdf: bytes) -> dict[str, str]:
    kodlar, son = {}, None
    for sayfa in PdfReader(io.BytesIO(pdf)).pages:
        for satir in sayfa.extract_text().splitlines():
            satir = _duz(satir)
            if m := re.match(r"(\d{4}) (\S.*)", satir):
                son = m[1]
                kodlar[son] = m[2]
            elif satir and son and not re.fullmatch(r"\d{1,3}|Kodu Nitelik Adı|.*Nitelik Kodları.*", satir):
                kodlar[son] += " " + satir
    return kodlar


def nitelik_kodlari(pdf: bytes, duzey: str) -> tuple[dict[str, str], dict[str, set[str]]]:
    """(nitelik kodu → açıklama, nitelik kodu → kapsadığı bölüm kodları)"""
    aciklama: dict[str, str] = {}
    bolumler: dict[str, set[str]] = {}
    for sayfa in PdfReader(io.BytesIO(pdf)).pages:
        for s in sayfa_satirlari(sayfa):
            if not re.fullmatch(DUZEYLER[duzey] + r"\d{3}", s[0]) or len(s) < 3:
                continue
            aciklama.setdefault(s[0], s[1])
            # Ortaöğretimde sütunlar alan kodu/dal/ad; dal ayrımı yapılmaz (geniş yorum).
            kaynak = s[2:3] if duzey == "ortaogretim" else s[2:]
            bolumler.setdefault(s[0], set()).update(re.findall(r"(?<!\d)\d{4}(?!\d)", " ".join(kaynak)))
    return aciklama, bolumler


def bolum_adlari(pdf: bytes, duzey: str) -> dict[str, str]:
    adlar, son = {}, None
    for sayfa in PdfReader(io.BytesIO(pdf)).pages:
        for satir in sayfa.extract_text().splitlines():
            satir = _duz(satir)
            if m := re.match(r"(\d{4}) (\S.*)", satir):
                son = m[1]
                ad = re.split(r" (?:-|\d{1,3}) (?=\S)", m[2])[0] if duzey == "ortaogretim" else m[2]
                adlar.setdefault(son, ad)
    return adlar


def imza(s: requests.Session, url: str) -> str:
    """Belge aynı adresle değiştirilmiş mi diye bakmak için."""
    r = getir(s, url, "HEAD", allow_redirects=True)
    return "|".join(r.headers.get(k, "") for k in ("ETag", "Last-Modified", "Content-Length"))


def coz(tercih: dict, pdf: dict[str, bytes]) -> dict:
    kadrolar, kodlar, bolumler = [], ozel_kosullar(pdf["ozel"]), {}
    for duzey in DUZEYLER:
        kadrolar += tablo_oku(pdf[f"tablo-{duzey}"], duzey)
        aciklama, kapsam = nitelik_kodlari(pdf[f"kod-{duzey}"], duzey)
        kodlar.update(aciklama)
        adlar = bolum_adlari(pdf[f"bolum-{duzey}"], duzey)
        # bölüm adı → o bölümün girdiği nitelik kodları
        ters: dict[str, set[str]] = {ad: set() for ad in adlar.values()}
        for kod, kapsanan in kapsam.items():
            for b in kapsanan:
                if b in adlar:
                    ters[adlar[b]].add(kod)
        bolumler[duzey] = {ad: sorted(k) for ad, k in sorted(ters.items())}
    kullanilan = {n for k in kadrolar for n in k["nitelik"]}
    if eksik := kullanilan - set(kodlar):
        raise OsymHatasi(f"açıklaması bulunamayan nitelik kodu: {sorted(eksik)[:5]}")
    for liste in bolumler.values():
        for ad in liste:
            liste[ad] = [k for k in liste[ad] if k in kullanilan]
    return {**tercih, "kodlar": {k: kodlar[k] for k in sorted(kullanilan)},
            "bolumler": bolumler, "kadrolar": kadrolar}


def topla(s: requests.Session, onceki: dict | None, simdi: str) -> dict | None:
    """Açık KPSS tercihi; yoksa None. Belgeler değişmediyse önceki sonuç aynen döner."""
    # Site ara sıra ana sayfa yerine başka sayfa veriyor: süren tercih kaybolmuşsa yeniden bakılır.
    for bekle in (0, *TEKRAR_BEKLEME_SN[1:]):
        time.sleep(bekle)
        tercih = tercih_bul(getir(s, ANA).content)
        if tercih or not (onceki and onceki["bitis"] > simdi):
            break
    if tercih is None or tercih["bitis"] < simdi:
        if onceki and onceki["bitis"] > simdi:
            raise OsymHatasi("tercih süresi bitmeden duyuru ana sayfadan kalktı")
        return None
    imzalar = {ad: imza(s, url) for ad, url in tercih["belgeler"].items()}
    if onceki and (onceki.get("surum"), onceki.get("belgeler"), onceki.get("imzalar")) == (
            SURUM, tercih["belgeler"], imzalar):
        return {**onceki, **tercih}
    pdf = {ad: getir(s, url).content for ad, url in tercih["belgeler"].items() if ad != "kilavuz"}
    return {"surum": SURUM, "imzalar": imzalar, **coz(tercih, pdf)}
