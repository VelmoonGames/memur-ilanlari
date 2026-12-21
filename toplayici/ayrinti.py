"""İlan ayrıntı metinleri: her ilanın şartlarının yazdığı sayfayı/PDF'i bir kez okur ve saklar.

Önbellek (kayit/ayrinti.json) yalnız bu bilgisayarda durur, yayımlanmaz. Bir ilanın ayrıntısı
okunamazsa o ilan "şartı okunamadı" kalır ve sonraki çalıştırmada yeniden denenir.
"""
from __future__ import annotations

import io
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

from bs4 import BeautifulSoup

from toplayici.http import KaynakEngellendi, getir, oturum
from toplayici.model import ISKUR, KAMUILAN, KARIYER
from toplayici.sartlar import EKSIK_SAYFA

ONBELLEK = Path(__file__).resolve().parent.parent / "kayit" / "ayrinti.json"
TAZELIK = timedelta(hours=48)  # kurum ilanı sonradan düzeltmiş olabilir
TAZELEME_SINIRI = 40           # bir çalıştırmada yeniden okunacak eski ilan (kaynak başına)
ARDISIK_HATA_SINIRI = 5        # site cevap vermiyorsa üstüne gitme

log = logging.getLogger("toplayici")


def duz(html: str) -> str:
    b = BeautifulSoup(html, "html.parser")
    for x in b(["script", "style"]):
        x.decompose()
    return re.sub(r"\s+", " ", b.get_text(" ")).strip()


def pdf_metni(icerik: bytes) -> str:
    """PDF'in yazısı; taranmış (resim) sayfanın yerine EKSIK_SAYFA işareti konur."""
    from pypdf import PdfReader
    sayfalar = []
    for sayfa in PdfReader(io.BytesIO(icerik)).pages:
        t = re.sub(r"\s+", " ", sayfa.extract_text() or "").strip()
        if len(t) < 60 and "/XObject" in (sayfa.get("/Resources") or {}):
            t = EKSIK_SAYFA
        sayfalar.append(t)
    return " ".join(x for x in sayfalar if x)


def _iskur(kayitlar: list[dict]) -> Callable[[dict], str | None]:
    def oku(k: dict) -> str | None:
        if "AcikIsIlanDetay.aspx?uiID=" not in k["link"]:
            return None
        return duz(getir(oturum(), k["link"]).text)
    return oku


def _kariyer(kayitlar: list[dict]) -> Callable[[dict], str | None]:
    kok = "https://api.kariyerkapisi.gov.tr/api"
    baslik = {"Origin": "https://kariyerkapisi.gov.tr", "Referer": "https://kariyerkapisi.gov.tr/isealim"}
    s = oturum()

    def bbsiz(metin: str | None) -> str:
        return duz(re.sub(r"\[/?[a-zA-Z*][^\]]{0,60}\]", " ", metin or ""))

    def oku(k: dict) -> str | None:
        if "kariyerkapisi.gov.tr/IlanDetay" not in k["link"]:
            return None  # duyuru: başka siteye gidiyor
        govde = {"ilanGuid": k["kaynak_id"]}
        ana = getir(s, f"{kok}/ilan/GetIlanPreviewPublic", method="POST", json=govde, headers=baslik)
        alt = getir(s, f"{kok}/altilan/GetAltIlanInfoByIlanIdPublic", method="POST", json=govde, headers=baslik)
        parca = [bbsiz(ana.json().get("ilanMetni")) if ana.status_code == 200 else ""]
        for a in (alt.json() if alt.status_code == 200 else []):
            parca += [bbsiz(a.get("ilanBaslik")), bbsiz(a.get("ilanMetni"))]
        return "\n".join(x for x in parca if x) or None
    return oku


def _kamuilan(kayitlar: list[dict]) -> Callable[[dict], str | None]:
    from toplayici.kaynaklar import kamuilan
    s = oturum()  # ayrıntı linkleri oturuma bağlı: listeyi okuyan oturumla açılır
    yollar = kamuilan.ayrinti_yollari(getir(s, kamuilan.ANA).text)

    def oku(k: dict) -> str | None:
        yol = yollar.get(k["kaynak_id"])
        if not yol:
            return None
        r = getir(s, kamuilan.ANA + yol, headers={"Referer": kamuilan.ANA})
        if not r.content.startswith(b"%PDF-"):
            raise ValueError("ayrıntı PDF değil")
        return pdf_metni(r.content) or None
    return oku


OKUYUCULAR = {ISKUR: _iskur, KARIYER: _kariyer, KAMUILAN: _kamuilan}


def _kaynagi_oku(ad: str, kayitlar: list[dict], onbellek: dict, simdi: datetime,
                 okuyucu: Callable) -> dict:
    """Bu kaynağın yeni ve eskimiş ilanlarını okur; okunan {anahtar: {zaman, metin}} döner."""
    def anahtar(k: dict) -> str:
        return f"{ad}:{k['kaynak_id']}"
    yeni = [k for k in kayitlar if anahtar(k) not in onbellek]
    eski = sorted((k for k in kayitlar if anahtar(k) in onbellek
                   and simdi - datetime.fromisoformat(onbellek[anahtar(k)]["zaman"]) > TAZELIK),
                  key=lambda k: onbellek[anahtar(k)]["zaman"])[:TAZELEME_SINIRI]
    if not yeni and not eski:
        return {}
    sonuc: dict = {}
    ardisik = 0
    try:
        oku = okuyucu(kayitlar)
    except Exception:  # noqa: BLE001 — ayrıntı okunamazsa liste yine yayımlanır
        log.exception("%s ayrıntıları okunamadı", ad)
        return {}
    for k in yeni + eski:
        try:
            sonuc[anahtar(k)] = {"zaman": simdi.isoformat(), "metin": oku(k)}
            ardisik = 0
        except KaynakEngellendi as e:
            log.warning("%s ayrıntıları engellendi, bırakıldı: %s", ad, e)
            break
        except Exception as e:  # noqa: BLE001
            ardisik += 1
            log.warning("%s ayrıntısı okunamadı (%s): %s", ad, k["kaynak_id"], e)
            if ardisik >= ARDISIK_HATA_SINIRI:
                log.warning("%s: art arda %d hata, bu tur bırakıldı", ad, ardisik)
                break
    log.info("%s: %d ayrıntı okundu", ad, len(sonuc))
    return sonuc


def metinler(ham: dict[str, list[dict]], simdi: datetime, yol: Path = ONBELLEK,
             okuyucular: dict[str, Callable] = OKUYUCULAR) -> dict[str, str | None]:
    """{anahtar: ayrıntı metni}. Okunamayan ilan sözlükte yoktur ya da None'dır."""
    try:
        onbellek = json.loads(yol.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        onbellek = {}
    with ThreadPoolExecutor(len(okuyucular)) as p:  # kaynaklar birbirini beklemesin
        isler = [p.submit(_kaynagi_oku, ad, ham.get(ad) or [], onbellek, simdi, o)
                 for ad, o in okuyucular.items()]
        for i in isler:
            onbellek.update(i.result())
    gecerli = {f"{ad}:{k['kaynak_id']}" for ad, liste in ham.items() for k in liste}
    onbellek = {a: v for a, v in onbellek.items() if a in gecerli}
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".tmp")
    gecici.write_text(json.dumps(onbellek, ensure_ascii=False), encoding="utf-8")
    gecici.replace(yol)
    return {a: v["metin"] for a, v in onbellek.items()}
