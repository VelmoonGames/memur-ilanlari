"""Saatlik çalıştırıcı: kaynakları topla → birleştir → docs/data/ilanlar.json → git push.

Bir kaynak hata verir ya da hiç ilan döndürmezse bu bir hatadır: o kaynağın son başarılı
verisi korunur, durumu sayfada uyarı olarak görünür. Diğer kaynaklar etkilenmez.
"""
from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from toplayici.birlestir import birlestir
from toplayici.model import Ilan

KOK = Path(__file__).resolve().parent.parent
VERI = KOK / "docs" / "data" / "ilanlar.json"
KAYIT = KOK / "kayit" / "toplayici.log"
SAKLAMA_GUN = 30  # bitişi bundan eski ilanlar dosyadan atılır

log = logging.getLogger("toplayici")


def calistir(bugun: date, simdi: datetime, kaynaklar: dict[str, Callable[[], list[Ilan]]],
             onceki: dict | None) -> dict:
    onceki = onceki or {}
    simdi_s = simdi.isoformat()
    durum, ham = {}, {}
    for ad, topla in kaynaklar.items():
        eski_durum = (onceki.get("kaynak_durum") or {}).get(ad) or {}
        try:
            ilanlar = topla()
            if not ilanlar:
                raise ValueError("hiç ilan okunamadı (site yapısı değişmiş olabilir)")
            ham[ad] = [i.to_dict() for i in ilanlar]
            durum[ad] = {"ok": True, "son_basari": simdi_s, "adet": len(ilanlar), "hata": None}
        except Exception as e:  # noqa: BLE001 — her hata bu kaynakla sınırlı kalmalı
            log.exception("%s okunamadı", ad)
            ham[ad] = (onceki.get("ham") or {}).get(ad) or []
            durum[ad] = {"ok": False, "son_basari": eski_durum.get("son_basari"),
                         "adet": len(ham[ad]), "hata": f"{type(e).__name__}: {e}"[:300]}

    sinir = bugun - timedelta(days=SAKLAMA_GUN)
    tum = [i for liste in ham.values() for i in map(Ilan.from_dict, liste)
           if i.bitis is None or i.bitis >= sinir]

    eski_gorulme = onceki.get("gorulme") or {}
    ilk_calisma = not onceki
    gorulme = {i.anahtar: eski_gorulme.get(i.anahtar, None if ilk_calisma else simdi_s)
               for i in tum}

    kayitlar = birlestir(tum)
    for k in kayitlar:
        zamanlar = [gorulme.get(x["anahtar"]) for x in k["kaynaklar"]]
        # Üyelerden biri bile eskiden beri biliniyorsa ilan yeni değildir.
        k["ilk_gorulme"] = None if any(z is None for z in zamanlar) else min(zamanlar)
    kayitlar.sort(key=lambda k: (k["bitis"] is None, k["bitis"] or "", k["kurum"]))

    return {"guncelleme": simdi_s, "kaynak_durum": durum, "ilanlar": kayitlar,
            "ham": ham, "gorulme": gorulme}


# pythonw ile görevden çalışırken git her çağrıda pencere açmasın.
_PENCERESIZ = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=KOK, capture_output=True, text=True,
                          encoding="utf-8", creationflags=_PENCERESIZ)


def _yayinla(simdi: datetime) -> None:
    _git("add", "docs/data/ilanlar.json")
    if _git("diff", "--cached", "--quiet").returncode == 0:
        log.info("veri değişmedi, commit yok")
        return
    r = _git("commit", "-m", f"veri: {simdi:%Y-%m-%d %H:%M}")
    if r.returncode != 0:
        log.error("commit başarısız: %s", r.stderr.strip())
        return
    r = _git("push", "--quiet")
    if r.returncode != 0:
        log.error("push başarısız (internet?): %s", r.stderr.strip())


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Memur ilan toplayıcı")
    p.add_argument("--yerel", action="store_true", help="git'e gönderme, sadece dosyayı yaz")
    a = p.parse_args(argv)

    KAYIT.parent.mkdir(exist_ok=True)
    hedefler: list[logging.Handler] = [logging.FileHandler(KAYIT, encoding="utf-8")]
    if sys.stdout is not None:  # pythonw'da konsol yok
        hedefler.append(logging.StreamHandler(sys.stdout))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=hedefler)

    from toplayici.http import oturum
    from toplayici.kaynaklar import iskur, kamuilan, kariyer
    from toplayici.model import ISKUR, KAMUILAN, KARIYER

    simdi = datetime.now().astimezone().replace(microsecond=0)
    bugun = simdi.date()
    s = oturum()
    kaynaklar = {
        KARIYER: lambda: kariyer.topla(s, bugun),
        KAMUILAN: lambda: kamuilan.topla(s, bugun),
        ISKUR: lambda: iskur.topla(s, bugun),
    }
    onceki = json.loads(VERI.read_text(encoding="utf-8")) if VERI.exists() else None
    veri = calistir(bugun, simdi, kaynaklar, onceki)
    for ad, d in veri["kaynak_durum"].items():
        log.info("%s: %s, %s ilan%s", ad, "tamam" if d["ok"] else "HATA", d["adet"],
                 f" — {d['hata']}" if d["hata"] else "")
    log.info("toplam %d kayıt", len(veri["ilanlar"]))

    VERI.parent.mkdir(parents=True, exist_ok=True)
    gecici = VERI.with_suffix(".tmp")
    gecici.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    gecici.replace(VERI)  # yarım yazılmış dosya yayımlanmasın
    if not a.yerel:
        _yayinla(simdi)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
