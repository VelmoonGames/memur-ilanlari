"""Şartına uyan yeni ilanları telefona gönderir (ntfy uygulaması, ücretsiz, üyeliksiz).

    python -m toplayici.bildirim ekle "Ad" "<sitede filtreleri seçince adres çubuğundaki bağlantı>"
    python -m toplayici.bildirim liste
    python -m toplayici.bildirim sil "Ad"

Kişiler ve kanal adları yalnız bu bilgisayarda, git'e girmeyen kayit/bildirim.json içinde durur.
ntfy.sh'e kişinin adı, puanı ya da filtresi gönderilmez; yalnız herkese açık ilan bilgisi gider.
Filtreler docs/app.js ile aynı sonucu vermelidir (tests/test_bildirim.py ikisini karşılaştırır).
"""
from __future__ import annotations

import json
import logging
import re
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

import requests

AYAR = Path(__file__).resolve().parent.parent / "kayit" / "bildirim.json"
SITE = "https://velmoongames.github.io/memur-ilanlari/"
SUNUCU = "https://ntfy.sh/"
TEK_TEK = 4  # bundan çok yeni ilan varsa tek özet mesajı gider
OZET_SATIR = 12
SESSIZ = (23, 8)  # gece gönderilmez; sabahki ilk güncellemede gider
UNUTMA_GUN = 60  # listeden kalkalı bu kadar olan ilan unutulur
TURKIYE = timezone(timedelta(hours=3))

VARSAYILAN_TUR = ["memur", "sozlesmeli", "isci", "diger"]
OGRENIM = {"ilkogretim", "ortaogretim", "onlisans", "lisans", "lisansustu"}
BELGE = {"ehliyet", "ustalik", "myk", "bilgisayar", "dil", "guvenlik"}

log = logging.getLogger("toplayici")


# ------------------------------------------------------------ filtre (docs/app.js karşılığı)

def katla(s: str | None) -> str:
    s = (s or "").replace("I", "ı").replace("İ", "i").lower()
    return " ".join(s.translate(str.maketrans("ışğüöç", "isguoc")).split())


def _puan(s: str) -> float | None:
    s = s.strip().replace(",", ".")
    return float(s) if re.fullmatch(r"\d{1,3}(\.\d+)?", s) and float(s) <= 100 else None


def filtre_oku(link: str) -> dict:
    """Sitenin adres çubuğundaki bağlantı → filtre"""
    u = urlsplit(link.strip().strip('"'))
    if u.hostname != urlsplit(SITE).hostname:
        raise ValueError("Bu bağlantı sitemizin değil. Sitede filtreleri seçip adres çubuğundakini kopyala.")
    p = {k: v[0] for k, v in parse_qs(u.query).items()}
    if p.get("sekme"):
        raise ValueError("Bildirim yalnız İlanlar sekmesi içindir. O sekmenin bağlantısını kopyala.")
    return {
        "q": p.get("q", ""), "sehir": p.get("sehir", ""), "kaynak": p.get("kaynak", ""),
        "turler": [t for t in p["tur"].split(",") if t] if "tur" in p else VARSAYILAN_TUR,
        "kisitli": p.get("kisitli") == "1",
        "ogrenim": p["ogrenim"] if p.get("ogrenim") in OGRENIM else "",
        "kpss": _puan(p.get("kpss", "")), "kpssYok": p.get("kpssyok") == "1",
        "belge": p["belge"] if p.get("belge") in BELGE else "",
    }


def _kapandi(i: dict, bugun: str, saat: str) -> bool:
    if not i["bitis"] or i["bitis"] > bugun:
        return False
    if i["bitis"] < bugun:
        return True
    m = re.search(r"T(\d{2}:\d{2})", i["tarih_ham"] or "")
    return bool(m) and m[1] not in ("23:59", "00:00") and saat >= m[1]


def _sart_uygun(i: dict, f: dict) -> bool:
    s = i.get("sartlar") or {}
    k = s.get("kpss") or {}
    if f["ogrenim"] and s.get("ogrenim") and f["ogrenim"] not in s["ogrenim"]:
        return False
    if f["kpss"] is not None and k.get("durum") == "puan" and k["min"] > f["kpss"]:
        return False
    if f["kpssYok"] and k and k["durum"] not in ("yok", "istege"):
        return False
    return not (f["belge"] and s.get("belgeler") is not None and f["belge"] not in s["belgeler"])


def uygun(i: dict, f: dict, bugun: str, saat: str) -> bool:
    if _kapandi(i, bugun, saat) or i["tur"] not in f["turler"] or (i["kisitlama"] and not f["kisitli"]):
        return False
    if not _sart_uygun(i, f):
        return False
    if f["kaynak"] and all(k["kaynak"] != f["kaynak"] for k in i["kaynaklar"]):
        return False
    if sehir := katla(f["sehir"]):
        if i["sehir"]:
            if katla(i["sehir"]) != sehir:
                return False
        elif f" {sehir} " not in f" {re.sub(r'[^a-z0-9]+', ' ', katla(i['kurum']))} ":
            return False
    metin = katla(" ".join(i[a] or "" for a in ("kurum", "baslik", "sehir", "kategori_ham", "tarih_ham")))
    return all(k in metin for k in katla(f["q"]).split())


# ------------------------------------------------------------ mesajlar

def _tarih(s: str | None) -> str:
    return datetime.strptime(s, "%Y-%m-%d").strftime("%d.%m.%Y") if s else "ilanda yazıyor"


def _anahtarlar(i: dict) -> list[str]:
    return [k["anahtar"] for k in i["kaynaklar"]]


def _sart_yazisi(i: dict) -> str:
    s = i.get("sartlar") or {}
    return "" if s.get("ogrenim") and s.get("kpss") else "\nBazı şartları okunamadı, ilana bak."


def mesajlar(yeni: list[dict]) -> list[dict]:
    if len(yeni) <= TEK_TEK:
        return [{
            "title": f"Yeni ilan: {i['kurum']}"[:200],
            "message": f"{i['baslik']}\n" + " · ".join(filter(None, [
                f"{i['adet']} kişi" if i["adet"] else "", i["sehir"] or "",
                f"Son başvuru: {_tarih(i['bitis'])}"])) + _sart_yazisi(i),
            # Doğrudan ilana gitmeyen kaynaklarda sitemizdeki karta gidilir.
            "click": i["link"] if i["link_kalici"] else f"{SITE}?q={quote(i['kurum'])}&tur={i['tur']}"
            + ("&kisitli=1" if i["kisitlama"] else ""),
        } for i in yeni]
    satir = [f"• {i['kurum']}: {i['baslik']} ({_tarih(i['bitis'])})"[:160] for i in yeni[:OZET_SATIR]]
    if len(yeni) > OZET_SATIR:
        satir.append(f"ve {len(yeni) - OZET_SATIR} ilan daha")
    return [{"title": f"{len(yeni)} yeni ilan var", "message": "\n".join(satir), "click": SITE}]


def _yolla(kanal: str, mesaj: dict) -> None:
    r = requests.post(SUNUCU, json={"topic": kanal, **mesaj}, timeout=20)
    r.raise_for_status()


# ------------------------------------------------------------ kişiler

def _oku(yol: Path) -> list[dict]:
    return json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else []


def _kaydet(yol: Path, kisiler: list[dict]) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".tmp")
    gecici.write_text(json.dumps(kisiler, ensure_ascii=False, indent=1), encoding="utf-8")
    gecici.replace(yol)


def _uyanlar(veri: dict, f: dict, simdi: datetime) -> list[dict]:
    t = simdi.astimezone(TURKIYE)
    return [i for i in veri["ilanlar"] if uygun(i, f, f"{t:%Y-%m-%d}", f"{t:%H:%M}")]


def _tercih_anahtari(veri: dict) -> str | None:
    o = veri.get("osym") or {}
    return f"osym:{o['donem']}" if o.get("acik") else None


def ekle(ad: str, link: str, veri: dict, simdi: datetime, yol: Path = AYAR, yolla=_yolla) -> tuple[dict, int]:
    """Kişiyi ekler; şu an uyan ilanlar bildirilmiş sayılır, yalnız bundan sonrakiler gider."""
    kisiler = _oku(yol)
    if any(katla(k["ad"]) == katla(ad) for k in kisiler):
        raise ValueError(f"{ad} zaten ekli. Değiştirmek için önce sil.")
    f = filtre_oku(link)
    uyan = _uyanlar(veri, f, simdi)
    gun = f"{simdi:%Y-%m-%d}"
    bilinen = {a: gun for i in uyan for a in _anahtarlar(i)}
    if t := _tercih_anahtari(veri):
        bilinen[t] = gun
    kanal = "memur-" + "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(16))
    kisi = {"ad": ad, "kanal": kanal, "filtre": f, "bildirilen": bilinen}
    yolla(kanal, {"title": "Bildirimler açık", "message": f"Şu an sana uyan {len(uyan)} ilan sitede. Yeni bir ilan çıkınca buradan haber gelecek.", "click": SITE})
    _kaydet(yol, [*kisiler, kisi])
    return kisi, len(uyan)


def gonder(veri: dict, simdi: datetime, yol: Path = AYAR, yolla=_yolla) -> None:
    """Saatlik görevden çağrılır. Gönderilemeyen ilan işaretlenmez, sonraki saatte yeniden denenir."""
    kisiler = _oku(yol)
    saat = simdi.astimezone(TURKIYE).hour
    if not kisiler or saat >= SESSIZ[0] or saat < SESSIZ[1]:
        return
    gun = f"{simdi:%Y-%m-%d}"
    sinir = f"{simdi - timedelta(days=UNUTMA_GUN):%Y-%m-%d}"
    listede = {a for i in veri["ilanlar"] for a in _anahtarlar(i)}
    for k in kisiler:
        b = k["bildirilen"]
        yeni = [i for i in _uyanlar(veri, k["filtre"], simdi) if not any(a in b for a in _anahtarlar(i))]
        try:
            if (t := _tercih_anahtari(veri)) and t not in b:
                o = veri["osym"]
                yolla(k["kanal"], {"title": f"{o['donem']} tercihleri açıldı",
                                   "message": f"{o['adet']} kadro sitede. Son gün: {_tarih(o['bitis'][:10])}",
                                   "click": f"{SITE}?sekme=tercih"})
                b[t] = gun
            if len(yeni) <= TEK_TEK:
                for i in yeni:
                    yolla(k["kanal"], mesajlar([i])[0])
                    b.update(dict.fromkeys(_anahtarlar(i), gun))
            else:
                yolla(k["kanal"], mesajlar(yeni)[0])
                b.update({a: gun for i in yeni for a in _anahtarlar(i)})
            if yeni:
                log.info("bildirim: 1 kişiye %d yeni ilan", len(yeni))
        except requests.RequestException as e:
            log.warning("bildirim gönderilemedi, sonraki saatte denenecek: %s", type(e).__name__)
        k["bildirilen"] = {a: gun if a in listede else g for a, g in b.items()
                           if a in listede or a.startswith("osym:") or g >= sinir}
        _kaydet(yol, kisiler)


# ------------------------------------------------------------ komut satırı

def _yonerge(kisi: dict) -> str:
    return (f"\n{kisi['ad']} için yapılacaklar (telefonda):\n"
            f"  1. App Store ya da Google Play'den \"ntfy\" uygulamasını kur, bildirim iznini ver.\n"
            f"  2. Uygulamada + düğmesine bas, konu (topic) adına şunu yaz:\n\n      {kisi['kanal']}\n\n"
            f"  3. Abone ol. Üyelik açmaya gerek yok.\n"
            f"Bu adı yalnız {kisi['ad']} bilsin: adı bilen herkes bu bildirimleri görebilir.\n")


def main(argv: list[str]) -> int:
    from toplayici.calistir import VERI
    try:
        if argv[:1] == ["ekle"] and len(argv) in (1, 3):
            ad, link = argv[1:] or (input("Kişinin adı: ").strip(), input("Sitede filtreleri seçince adres çubuğundaki bağlantı: "))
            if not ad:
                raise ValueError("Ad boş olamaz.")
            kisi, adet = ekle(ad, link, json.loads(VERI.read_text(encoding="utf-8")), datetime.now().astimezone())
            print(f"\nEklendi. Şu an uyan {adet} ilan var; bunlar için bildirim gelmez, yeni çıkanlar için gelir.")
            print(_yonerge(kisi))
        elif argv == ["liste"]:
            for k in _oku(AYAR):
                print(f"{k['ad']}: {k['kanal']}  {json.dumps({a: v for a, v in k['filtre'].items() if v}, ensure_ascii=False)}")
        elif argv[:1] == ["sil"] and len(argv) == 2:
            kisiler = _oku(AYAR)
            kalan = [k for k in kisiler if katla(k["ad"]) != katla(argv[1])]
            if len(kalan) == len(kisiler):
                raise ValueError(f"{argv[1]} ekli değil.")
            _kaydet(AYAR, kalan)
            print(f"{argv[1]} silindi, artık bildirim gitmez.")
        else:
            print(__doc__)
            return 2
    except (ValueError, requests.RequestException) as e:
        print(f"Olmadı: {e}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
