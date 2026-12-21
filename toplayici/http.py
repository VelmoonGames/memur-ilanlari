"""Kaynak sitelere nazik HTTP istekleri: tanıtıcı UA, bekleme, zaman aşımı, birkaç tekrar."""
from __future__ import annotations

import time

import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) memur-ilan-paneli/1.0"
BEKLEME_SN = 1.0
TEKRAR_BEKLEME_SN = (0, 2, 4, 8)  # her denemeden önce ek bekleme; ÖSYM ara sıra bağlantıyı kesiyor
ZAMAN_ASIMI_SN = 30


class KaynakEngellendi(Exception):
    """Kaynak isteği bilinçli olarak reddetti (403/429)."""


def oturum() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "tr-TR,tr;q=0.9"})
    return s


def getir(s: requests.Session, url: str, method: str = "GET", **kw) -> requests.Response:
    son_hata: Exception | None = None
    for ek in TEKRAR_BEKLEME_SN:
        time.sleep(BEKLEME_SN + ek)
        try:
            r = s.request(method, url, timeout=ZAMAN_ASIMI_SN, **kw)
        except requests.RequestException as e:
            son_hata = e
            continue
        if r.status_code in (403, 429):
            raise KaynakEngellendi(f"{url} → {r.status_code}")
        r.raise_for_status()
        return r
    raise son_hata  # type: ignore[misc]
