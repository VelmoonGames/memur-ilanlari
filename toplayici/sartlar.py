"""İlan metninden öğrenim, KPSS ve belge şartlarını çıkarır (saf fonksiyonlar).

İlke: sayfadaki filtre yalnız burada KESİN çıkan şarta göre ilan gizler. Bu yüzden emin
olunamayan her alan None kalır ("okunamadı") ve ilan gizlenmez. Yanlışlıkla fazla göstermek,
uygun bir ilanı saklamaktan iyidir.

Sonuç: {"ogrenim": [düzey] | None, "ogrenim_kesin": bool, "belgeler": [ad] | None,
        "kpss": None | {"durum": "puan", "min", "max"} | {"durum": "var" | "yok" | "ekpss" | "istege"}}
"""
from __future__ import annotations

import re

from toplayici.model import ISKUR
from toplayici.tur import tr_buyuk

DUZEYLER = ["ilkogretim", "ortaogretim", "onlisans", "lisans", "lisansustu"]
EKSIK_SAYFA = "[OKUNAMAYAN SAYFA]"  # ayrinti.pdf_metni taranmış/boş sayfa yerine koyar
EN_KISA_METIN = 800

_ISKUR_DUZEY = {"İlköğretim": "ilkogretim", "İlkokul": "ilkogretim", "Ortaokul": "ilkogretim",
                "Ortaöğretim": "ortaogretim", "Önlisans": "onlisans", "Lisans": "lisans",
                "Yüksek Lisans": "lisansustu", "Doktora": "lisansustu"}
_ISKUR_DUZEY_RE = re.compile(r"\b(Yüksek Lisans|Doktora|Önlisans|Lisans|Ortaöğretim|İlköğretim|Ortaokul|İlkokul)\b")


def _i(desen: str) -> re.Pattern:
    return re.compile(desen, re.I)


# --------------------------------------------------------------- KPSS

_KPSS = r"(?:KPSS|Kamu\s+Personel\w*\s+Seçme|\bP\s?\d{1,3}\b)"
_BASKA_SINAV = _i(r"YDS|YÖK-?DİL|ALES|sözlü|yazılı|mülakat|uygulamalı|giriş sınav|yarışma|tam puan|muaf"
                  r"|yabancı dil|İngilizce|yüzde|%|toplam|kontenjan")
_SAYI = r"(?<![\dPp%.,/])(?<!P )([5-9]\d)(?:[.,]\d+)?(?![\d%/])"
_TABAN_1 = _i(_KPSS + r"(?P<ara>[^•\n]{0,190}?)(?:en\s+az|asgari|minimum|en\s+düşük)\s+(?:\w+\s+)?\(?" + _SAYI
              + r"\)?(?P<son>[^•\n]{0,45})")
_TABAN_2 = _i(_KPSS + r"(?P<ara>[^•\n]{0,190}?)" + _SAYI
              + r"(?P<son>\s*(?:\([^)]{0,20}\))?\s*(?:puan\s+)?(?:ve|veya|ya\s+da)\s+(?:daha\s+)?(?:üzeri|üstü|üst|fazla|yukarı)[^•\n]{0,30})")
_TABLO_BASLIK = _i(r"(?:KPSS\s+)?(?:taban|asgari|en\s+az)\s+puan")
_TABLO = re.compile(r"\bP\s?\d{1,3}\s+(?:En az\s+)?([5-9]\d)(?=\s|$)")
_KOD = re.compile(r"(?:KPSS\s*|\b)P\s?(\d{1,3})\b")
_ISTEGE = _i(r"KPSS[^•\n]{0,200}(?:olmayan|bulunmayan|ibraz\s+etme\w*)[^•\n]{0,160}(?:kabul\s+edil|dikkate\s+alın|olarak\s+değerlendir)")
_VAR = _i(r"KPSS[^•\n]{0,80}puan|KPSSP?\s?\(?P?\s?\d|Kamu\s+Personel\w*\s+Seçme\s+Sınav[^•\n]{0,120}(?:puan|gir)")
_ARANMAZ = _i(r"(?:KPSS|Kamu\s+Personel\w*\s+Seçme)[^•\n.]{0,60}"
              r"(?:aranma(?:z|yacak|maktadır|ksızın|dan)|şartı\s+yok|gerekme(?:z|memekte)|istenme(?:z|yecek|mekte))")
_GENEL_TABAN = _i(r"belirtilen|yer\s+verilen|herhangi\s+bir")


def _son_cumle(parca: str) -> str:
    """Tabanın yazdığı cümle: önceki cümledeki puan türleri bu tabana sayılmaz."""
    son = re.split(r"[.;]\s+(?=[A-ZÇĞİÖŞÜ(•-])", parca)[-1]
    return son if re.search(_KPSS, son, re.I) else parca


def _serbest_kpss(t: str) -> dict | None:
    if not re.search(r"K\s?P\s?S\s?S|Kamu\s+Personel\w*\s+Seçme", t, re.I):
        return {"durum": "yok"}
    if _ARANMAZ.search(t):
        # Bazı kadrolar KPSS'siz, bazıları KPSS'li olabilir: yalnız başka iz yoksa "yok" de.
        baska = _KOD.search(t) or _TABAN_1.search(t) or _TABAN_2.search(t)
        return None if baska else {"durum": "yok"}
    if _ISTEGE.search(t):
        return {"durum": "istege"}
    puanlar: list[int] = []
    puanli_kodlar: set[str] = set()
    genel = False
    for desen in (_TABAN_1, _TABAN_2):
        for m in desen.finditer(t):
            cumle = _son_cumle(t[m.start():m.start(2)])
            if _BASKA_SINAV.search(cumle) or not _i("puan").search(cumle + m["son"]):
                continue
            puanlar.append(int(m.group(2)))
            kodlar = set(_KOD.findall(cumle))
            puanli_kodlar |= kodlar
            if not kodlar and _GENEL_TABAN.search(cumle):
                genel = True  # "tabloda belirtilen puan türlerinden en az 80": hepsini kapsar
    if _TABLO_BASLIK.search(t):
        for m in _TABLO.finditer(t):
            puanlar.append(int(m.group(1)))
            puanli_kodlar |= set(_KOD.findall(m.group(0)))
    if not puanlar:
        return {"durum": "var"} if _VAR.search(t) else None
    # Tabanı okunamayan başka bir puan türü varsa en düşük taban bilinemez.
    if not genel and set(_KOD.findall(t)) - puanli_kodlar:
        return {"durum": "var"}
    return {"durum": "puan", "min": min(puanlar), "max": max(puanlar)}


# --------------------------------------------------------------- öğrenim

_BAGLAM = r"[^•\n]{0,110}?(?:mezun|bitir|program|düzey|diploma|derece|öğrenim)"
_DUZEY_RE = {
    "ilkogretim": _i(r"(?:ilköğretim|ilkokul|ortaokul)" + _BAGLAM),
    "ortaogretim": _i(r"(?:orta\s?öğretim|\blise(?:si|leri|lerin|nin)?\b)" + _BAGLAM),
    "onlisans": _i(r"(?:ön\s?-?\s?lisans|meslek\s+yüksek\s?okul|\biki\s+yıllık|\b2\s+yıllık)" + _BAGLAM),
    "lisans": _i(r"(?<!ön)(?<!ön[ -])(?<!yüksek )(?<!yükseklisans)(?:\blisans(?!üstü)|fakülte|(?:dört|4)(?:\s+\(dört\))?\s+yıl(?:lık|\s+süreli))" + _BAGLAM),
    "lisansustu": _i(r"(?:yüksek\s+lisans|lisansüstü|doktora|tıpta\s+uzmanlık)" + _BAGLAM),
}


_EN_AZ = _i(r"en\s+az\s+(?:bir\s+)?((?:ilköğretim|ilkokul|orta\s?öğretim|lise\b|ön\s?-?\s?lisans)[^•\n.]{0,60}?(?:mezun|diploma|düzey))")
# "lisans mezuniyeti bulunmamak", "lisans programında kayıtlı öğrenci", not dökümü: aranan düzey değil
_OLUMSUZ = _i(r"mezun\w*\s+(?:bulunma|olma)(?:mak|ması|yan)|kayıtlı|öğrencisi|öğrenci\s+ol|transkript|not\s+çizelge")


def _serbest_ogrenim(t: str, baslik: str) -> list[str] | None:
    b = tr_buyuk(baslik)
    if "ÖĞRETİM ÜYE" in b:
        return ["lisansustu"]  # öğretim üyeliği kanunen doktora/uzmanlık ister
    bulunan = {d for d, r in _DUZEY_RE.items()
               if any(not _OLUMSUZ.search(t[m.start():m.end() + 30]) for m in r.finditer(t))}
    for m in _EN_AZ.finditer(t):  # "en az lise mezunu": üst düzeyler de başvurabilir
        en_az = next(i for i, d in enumerate(DUZEYLER) if _DUZEY_RE[d].match(t, m.start(1)))
        bulunan |= set(DUZEYLER[en_az:DUZEYLER.index("lisans") + 1])
    for kod in map(int, _KOD.findall(t)):  # KPSS puan türü öğrenim düzeyini belirler
        bulunan.add("onlisans" if kod == 93 else "ortaogretim" if kod == 94 else "lisans")
    return [d for d in DUZEYLER if d in bulunan] or None


# --------------------------------------------------------------- belgeler

_BELGE_RE = {
    "ehliyet": _i(r"sınıf\w*\s+(?:sürücü|ehliyet)|sürücü\s+belgesine\s+sahip|\bSRC\b"),
    "ustalik": _i(r"(?:ustalık|kalfalık)"),
    "myk": _i(r"mesleki\s+yeterlilik\s+belge|\bMYK\b"),
    "bilgisayar": _i(r"bilgisayar\w*\s+(?:işletmen|kullan|operatör)\w*[^•\n.]{0,50}(?:sertifika|belge|seritifika)"),
    "dil": re.compile(r"\b(?:e-?YDS|YDS|YÖKDİL|YÖK ?DİL|KPDS|TOEFL|YDT)\b"),
    "guvenlik": _i(r"\b5188\b|güvenlik\s+görevlisi\s+kimlik"),
}


def _belgeler(t: str) -> list[str]:
    return [ad for ad, r in _BELGE_RE.items() if r.search(t)]


# --------------------------------------------------------------- giriş noktaları

def _iskur(t: str) -> dict:
    m = re.search(r"Öğrenim ve Kişisel Bilgiler(.*?)(?:× İlan Geri|$)", t, re.S)
    bolum = m.group(1) if m else ""
    ogrenim = None
    enaz = re.search(r"En Az Öğrenim Seviyesi\s*:\s*(.+?)(?=En Fazla|$)", bolum)
    encok = re.search(r"En Fazla Öğrenim Seviyesi\s*:\s*(.+)", bolum)
    if enaz:
        a = _ISKUR_DUZEY_RE.search(enaz.group(1))
        b = _ISKUR_DUZEY_RE.search(encok.group(1)) if encok else None
        if a:
            i = DUZEYLER.index(_ISKUR_DUZEY[a.group(1)])
            j = DUZEYLER.index(_ISKUR_DUZEY[b.group(1)]) if b else len(DUZEYLER) - 1
            ogrenim = DUZEYLER[i:j + 1] or None
    else:
        kume = {_ISKUR_DUZEY[x] for x in _ISKUR_DUZEY_RE.findall(bolum)}
        ogrenim = [d for d in DUZEYLER if d in kume] or None

    if re.search(r"\(EKPSS\)|EKPSS[’']ye tabi", t):
        kpss = {"durum": "ekpss"}
    elif "KPSS" not in t:
        kpss = {"durum": "yok"}
    else:
        p = [int(x) for x in re.findall(r"geçerli KPSS puan türünden en az (\d{2}) puan", t)]
        kpss = {"durum": "puan", "min": min(p), "max": max(p)} if p else None
    # Matbu "genel hususlar" bölümü belge şartı değildir.
    ozel = t.split("işlem yapma hakları saklıdır", 1)[-1]
    return {"ogrenim": ogrenim, "ogrenim_kesin": ogrenim is not None, "kpss": kpss,
            "belgeler": _belgeler(ozel) if m else None}


def _okunakli(t: str) -> bool:
    if len(t) < EN_KISA_METIN or len(re.findall(r"/i?\d+", t)) > len(t) / 40:
        return False  # taranmış ya da yazı tipi bozuk PDF
    return len(re.findall(r"başvuru|aday|mezun|olmak|sınav", t, re.I)) >= 5


def cikar(kaynak: str, baslik: str, metin: str | None) -> dict | None:
    """Bir kaynaktaki ilanın şartları; hiçbir şey okunamadıysa None."""
    t = re.sub(r"[ \t\r\f\v\xa0]+", " ", (metin or "").replace("Ġ", "İ").replace("ġ", "ş").replace("Ģ", "ş"))
    if kaynak == ISKUR and t:
        s = _iskur(t)
    elif _okunakli(t):
        eksik = EKSIK_SAYFA in t
        s = {"ogrenim": _serbest_ogrenim(f"{baslik}\n{t}", baslik), "ogrenim_kesin": False,
             "kpss": _serbest_kpss(t), "belgeler": _belgeler(t)}
        if eksik:  # görülmeyen sayfada başka kadro/şart olabilir
            if "ÖĞRETİM ÜYE" not in tr_buyuk(baslik):
                s["ogrenim"] = None
            s["belgeler"] = None
            if s["kpss"] and s["kpss"]["durum"] in ("puan", "var"):
                s["kpss"] = {"durum": "var"}
            else:
                s["kpss"] = None
    else:
        s = {"ogrenim": ["lisansustu"] if "ÖĞRETİM ÜYE" in tr_buyuk(baslik) else None,
             "ogrenim_kesin": False, "kpss": None, "belgeler": None}
    if s["kpss"] is None and re.search(r"ÖSYM.*YERLEŞTİRME", tr_buyuk(baslik)):
        s["kpss"] = {"durum": "var"}  # merkezi yerleştirme KPSS puanıyla yapılır
    return s if any(s[k] is not None for k in ("ogrenim", "kpss", "belgeler")) else None


def birlesik(sartlar: list[dict | None]) -> dict | None:
    """Aynı ilanın farklı sitelerdeki şartları: en geniş (en az eleyen) yorum."""
    l = [s for s in sartlar if s]
    if len(l) <= 1:
        return l[0] if l else None
    og = [s["ogrenim"] for s in l if s["ogrenim"]]
    kp = [s["kpss"] for s in l if s["kpss"]]
    be = [s["belgeler"] for s in l if s["belgeler"] is not None]
    if kp and all(k["durum"] == "puan" for k in kp):
        kpss = {"durum": "puan", "min": min(k["min"] for k in kp), "max": max(k["max"] for k in kp)}
    elif len({k["durum"] for k in kp}) == 1:
        kpss = kp[0]
    elif {k["durum"] for k in kp} == {"puan", "var"}:
        kpss = {"durum": "var"}
    else:
        kpss = None  # siteler çelişiyor
    return {"ogrenim": [d for d in DUZEYLER if any(d in o for o in og)] or None,
            "ogrenim_kesin": all(s["ogrenim_kesin"] for s in l), "kpss": kpss,
            "belgeler": [b for b in _BELGE_RE if any(b in x for x in be)] if be else None}
