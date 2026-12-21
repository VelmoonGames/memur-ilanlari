"""Saatlik çalıştırıcı: kaynakları topla → birleştir → docs/data/ilanlar.json → git push.

Bir kaynak hata verir ya da hiç ilan döndürmezse bu bir hatadır: o kaynağın son başarılı
verisi korunur, durumu sayfada uyarı olarak görünür. Diğer kaynaklar etkilenmez.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from toplayici import sartlar
from toplayici.birlestir import birlestir
from toplayici.model import Ilan

KOK = Path(__file__).resolve().parent.parent
VERI = KOK / "docs" / "data" / "ilanlar.json"
OSYM_VERI = KOK / "docs" / "data" / "osym.json"  # KPSS tercih kadroları; yalnız değişince yazılır
KAYIT = KOK / "kayit" / "toplayici.log"
SAKLAMA_GUN = 30  # bitişi bundan eski ilanlar dosyadan atılır
# Önceki başarılı okumanın yarısından azı gelirse (ve önce en az 10 ilan varsa) site yapısı
# kısmen bozulmuş olabilir: eski veri korunur. Düşüş 3 saat sürerse gerçek kabul edilir.
DUSUS_ORANI = 0.5
DUSUS_ALT_SINIR = 10
DUSUS_KABUL_SAAT = 3

log = logging.getLogger("toplayici")


class _AniDusus(Exception):
    def __init__(self, mesaj: str, suphe: int):
        super().__init__(mesaj)
        self.suphe = suphe


def calistir(bugun: date, simdi: datetime, kaynaklar: dict[str, Callable[[], list[Ilan]]],
             onceki: dict | None,
             metinler: Callable[[dict], dict[str, str | None]] | None = None) -> dict:
    onceki = onceki or {}
    simdi_s = simdi.isoformat()
    durum, ham = {}, {}
    for ad, topla in kaynaklar.items():
        eski_durum = (onceki.get("kaynak_durum") or {}).get(ad) or {}
        try:
            ilanlar = topla()
            if not ilanlar:
                raise ValueError("hiç ilan okunamadı (site yapısı değişmiş olabilir)")
            eski_adet = len((onceki.get("ham") or {}).get(ad) or [])
            suphe = eski_durum.get("suphe", 0) + 1
            if (eski_adet >= DUSUS_ALT_SINIR and len(ilanlar) < eski_adet * DUSUS_ORANI
                    and suphe < DUSUS_KABUL_SAAT):
                raise _AniDusus(f"ani düşüş: {eski_adet} → {len(ilanlar)} ilan; eski veri "
                                f"korunuyor (site yapısı kısmen değişmiş olabilir)", suphe)
            ham[ad] = [i.to_dict() for i in ilanlar]
            durum[ad] = {"ok": True, "son_basari": simdi_s, "adet": len(ilanlar), "hata": None}
        except Exception as e:  # noqa: BLE001 — her hata bu kaynakla sınırlı kalmalı
            log.exception("%s okunamadı", ad)
            ham[ad] = (onceki.get("ham") or {}).get(ad) or []
            durum[ad] = {"ok": False, "son_basari": eski_durum.get("son_basari"),
                         "adet": len(ham[ad]), "hata": f"{type(e).__name__}: {e}"[:300]}
            if isinstance(e, _AniDusus):
                durum[ad]["suphe"] = e.suphe

    sinir = bugun - timedelta(days=SAKLAMA_GUN)
    tum = [i for liste in ham.values() for i in map(Ilan.from_dict, liste)
           if i.bitis is None or i.bitis >= sinir]

    eski_gorulme = onceki.get("gorulme") or {}
    ilk_calisma = not onceki
    gorulme = {i.anahtar: eski_gorulme.get(i.anahtar, None if ilk_calisma else simdi_s)
               for i in tum}

    kayitlar = birlestir(tum)
    try:
        metin = metinler(ham) if metinler else {}
    except Exception:  # noqa: BLE001 — şartlar okunamasa da liste yayımlanır
        log.exception("ilan ayrıntıları okunamadı")
        metin = {}
    baslik = {i.anahtar: (i.kaynak, i.baslik) for i in tum}
    for k in kayitlar:
        k["sartlar"] = sartlar.birlesik([sartlar.cikar(*baslik[x["anahtar"]], metin.get(x["anahtar"]))
                                         for x in k["kaynaklar"]])
        zamanlar = [gorulme.get(x["anahtar"]) for x in k["kaynaklar"]]
        # Üyelerden biri bile eskiden beri biliniyorsa ilan yeni değildir.
        k["ilk_gorulme"] = None if any(z is None for z in zamanlar) else min(zamanlar)
    kayitlar.sort(key=lambda k: (k["bitis"] is None, k["bitis"] or "", k["kurum"]))

    return {"guncelleme": simdi_s, "kaynak_durum": durum, "ilanlar": kayitlar,
            "ham": ham, "gorulme": gorulme}


def osym_adimi(topla: Callable[[dict | None], dict | None], onceki: dict | None,
               onceki_durum: dict | None, simdi: datetime) -> tuple[dict | None, dict]:
    """KPSS tercih kadroları: (yazılacak veri ya da None, sayfada görünecek durum).

    Okuma başarısızsa eski kadrolar tercih bitene kadar durur, sayfada uyarı çıkar.
    """
    simdi_s = simdi.isoformat()
    try:
        veri, hata, son = topla(onceki), None, simdi_s
    except Exception as e:  # noqa: BLE001 — ÖSYM hatası ilanları etkilemez
        log.exception("ÖSYM tercih kadroları okunamadı")
        veri, hata = onceki, f"{type(e).__name__}: {e}"[:300]
        son = (onceki_durum or {}).get("son_basari")
    durum = {"ok": hata is None, "hata": hata, "son_basari": son, "acik": False}
    if veri and veri["bitis"] >= simdi_s[:16]:
        durum.update(acik=True, adet=len(veri["kadrolar"]),
                     **{k: veri[k] for k in ("donem", "baslangic", "bitis")})
    return (veri if veri != onceki else None), durum


# pythonw ile görevden çalışırken git her çağrıda pencere açmasın.
_PENCERESIZ = getattr(subprocess, "CREATE_NO_WINDOW", 0)


KILIT = KOK / "kayit" / "calisiyor.kilit"
KILIT_ESKIME_SN = 30 * 60  # bundan eski kilit takılı kalmış sayılır
YAYIN_DALI = "main"


def _git(kok: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=kok, capture_output=True, text=True,
                          encoding="utf-8", creationflags=_PENCERESIZ)


def _yayina_uygun(kok: Path) -> str | None:
    """Yayınlamaya engel bir durum varsa açıklamasını döner."""
    dal = _git(kok, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if dal != YAYIN_DALI:
        return f"'{dal}' dalındasın, yalnız '{YAYIN_DALI}' dalından yayınlanır"
    for yol in ("rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD"):
        g = _git(kok, "rev-parse", "--git-path", yol).stdout.strip()
        if g and (kok / g).exists():
            return f"yarım kalmış bir git işlemi var ({yol})"
    return None


def _yayinla(simdi: datetime, kok: Path = KOK, veri: Path = VERI, ek: Path = OSYM_VERI) -> None:
    engel = _yayina_uygun(kok)
    if engel:
        log.warning("yayınlanmadı: %s", engel)
        return
    yollar = [y.relative_to(kok).as_posix() for y in (veri, ek)
              if y.is_relative_to(kok) and y.exists()]
    _git(kok, "add", "--", *yollar)
    if _git(kok, "diff", "--cached", "--quiet", "--", *yollar).returncode == 0:
        log.info("veri değişmedi, commit yok")
        return
    # Yalnız veri dosyaları: kullanıcının hazırladığı başka değişiklikler commit'e girmez.
    r = _git(kok, "commit", "-m", f"veri: {simdi:%Y-%m-%d %H:%M}", "--", *yollar)
    if r.returncode != 0:
        log.error("commit başarısız: %s", r.stderr.strip())
        return
    if _git(kok, "push", "--quiet").returncode == 0:
        return
    # GitHub'da başka bir değişiklik olmuş olabilir: bir kez üstüne alıp tekrar dene.
    r = _git(kok, "pull", "--rebase", "--autostash", "--quiet")
    if r.returncode != 0:
        _git(kok, "rebase", "--abort")
        log.error("push reddedildi ve otomatik birleştirilemedi, elle bakılmalı: %s",
                  r.stderr.strip())
        return
    r = _git(kok, "push", "--quiet")
    if r.returncode != 0:
        log.error("push başarısız (internet?): %s", r.stderr.strip())


def kilit_al(yol: Path = KILIT) -> bool:
    """Aynı anda iki toplayıcı çalışmasın (saatlik görev + elle çalıştırma)."""
    yol.parent.mkdir(parents=True, exist_ok=True)
    try:
        if time.time() - yol.stat().st_mtime > KILIT_ESKIME_SN:
            yol.unlink(missing_ok=True)
    except FileNotFoundError:
        pass
    try:
        os.close(os.open(yol, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        return True
    except FileExistsError:
        return False


def kilit_birak(yol: Path = KILIT) -> None:
    yol.unlink(missing_ok=True)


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

    if not kilit_al():
        log.warning("başka bir toplayıcı zaten çalışıyor, bu çalıştırma atlandı")
        return 0
    try:
        return _calistir_ve_yaz(a.yerel)
    finally:
        kilit_birak()


def _yaz(yol: Path, metin: str) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".tmp")
    gecici.write_text(metin, encoding="utf-8")
    gecici.replace(yol)  # yarım yazılmış dosya yayımlanmasın


def _calistir_ve_yaz(yerel: bool) -> int:
    from toplayici import ayrinti, bildirim
    from toplayici.http import oturum
    from toplayici.kaynaklar import iskur, kamuilan, kariyer, osym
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
    veri = calistir(bugun, simdi, kaynaklar, onceki, lambda ham: ayrinti.metinler(ham, simdi))
    for ad, d in veri["kaynak_durum"].items():
        log.info("%s: %s, %s ilan%s", ad, "tamam" if d["ok"] else "HATA", d["adet"],
                 f" — {d['hata']}" if d["hata"] else "")
    log.info("toplam %d kayıt", len(veri["ilanlar"]))
    okunan = [k["sartlar"] or {} for k in veri["ilanlar"]]
    log.info("şartlar: öğrenim %d, KPSS %d ilanda okundu",
             sum(bool(s.get("ogrenim")) for s in okunan), sum(bool(s.get("kpss")) for s in okunan))

    osym_onceki = json.loads(OSYM_VERI.read_text(encoding="utf-8")) if OSYM_VERI.exists() else None
    osym_veri, veri["osym"] = osym_adimi(
        lambda eski: osym.topla(s, eski, simdi.isoformat()[:16]), osym_onceki,
        (onceki or {}).get("osym"), simdi)
    d = veri["osym"]
    log.info("ÖSYM: %s", d["hata"] or (f"{d['donem']}, {d['adet']} kadro" if d["acik"]
                                       else "açık KPSS tercihi yok"))

    if osym_veri:
        _yaz(OSYM_VERI, json.dumps(osym_veri, ensure_ascii=False, separators=(",", ":")))
    _yaz(VERI, json.dumps(veri, ensure_ascii=False, indent=1))
    if not yerel:
        _yayinla(simdi)
        try:  # siteden sonra: bildirime basan ilanı sitede bulsun
            bildirim.gonder(veri, simdi)
        except Exception:  # noqa: BLE001 — bildirim hatası toplamayı bozmaz
            log.exception("bildirimler gönderilemedi")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
