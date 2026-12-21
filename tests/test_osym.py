from datetime import datetime
from functools import cache
from pathlib import Path

import pytest

from toplayici.calistir import osym_adimi
from toplayici.denetle import kontrol_osym
from toplayici.kaynaklar import osym

F = Path(__file__).parent / "fixtures" / "osym"
SIMDI = datetime.fromisoformat("2026-12-21T14:00:00+03:00")


@cache
def _tablo(duzey):
    return osym.tablo_oku((F / f"tablo-{duzey}.pdf").read_bytes(), duzey)


def _kadro(duzey, kod):
    return next(k for k in _tablo(duzey) if k["kod"] == kod)


def test_ana_sayfadan_tercih():
    t = osym.tercih_bul((F / "ana.html").read_bytes())
    assert (t["donem"], t["baslangic"], t["bitis"]) == (
        "KPSS-2026/2", "2026-12-17T14:45", "2026-12-24T23:59")
    assert "tablo-2on-lisans" in t["belgeler"]["tablo-onlisans"]
    assert "tablo-3-lisans" in t["belgeler"]["tablo-lisans"]
    assert "/on-lisans-mezunlari" in t["belgeler"]["kod-onlisans"]
    assert "/lisans-mezunlari" in t["belgeler"]["kod-lisans"]


def test_ekpss_ve_bos_sayfa_tercih_sayilmaz():
    ham = (F / "ana.html").read_text(encoding="utf-8")
    assert osym.tercih_bul(ham.replace("KPSS-2026-2:", "EKPSS-2026:")) is None
    assert osym.tercih_bul("<html></html>") is None


def test_belge_eksikse_hata():
    ham = (F / "ana.html").read_text(encoding="utf-8").replace("Özel Koşullar", "Başka Belge")
    with pytest.raises(osym.OsymHatasi, match="ozel"):
        osym.tercih_bul(ham)


def test_ortaogretim_tablosu():
    assert _kadro("ortaogretim", "102011375") == {
        "kod": "102011375", "duzey": "ortaogretim", "kurum": "ULAŞTIRMA VE ALTYAPI BAKANLIĞI",
        "unvan": "DESTEK PERSONELİ", "istihdam": "SÖZLEŞMELİ PERSONEL", "il": "YALOVA",
        "ilce": "MERKEZ", "birim": "", "teskilat": "TAŞRA", "sinif": "", "derece": "",
        "adet": 1, "nitelik": ["2001", "6262", "7348"]}


def test_lisans_tablosu_iki_satirli_hucre():
    k = _kadro("lisans", "302016968")
    assert (k["kurum"], k["unvan"], k["il"], k["ilce"]) == (
        "YÜKSEKÖĞRETİM KURULU BAŞKANLIĞI", "MEMUR", "ANKARA", "")
    assert (k["sinif"], k["derece"], k["adet"], k["nitelik"]) == ("GİH", "7", 7, ["4001"])


def test_bolunen_ilce_adi():
    assert osym._ilce("ŞEREFLİKOÇHİSA R") == "ŞEREFLİKOÇHİSAR"
    assert osym._ilce("KONAK(ALSANC AK)") == "KONAK(ALSANCAK)"
    assert osym._ilce("TÜM İLÇELER") == "TÜM İLÇELER"


@pytest.mark.parametrize("sutun,deger", [(5, "MERKEZ"), (3, "YALOVA"), (10, ""), (11, "7348x")])
def test_kayan_hucre_hata_verir(monkeypatch, sutun, deger):
    gercek = osym.sayfa_satirlari

    def bozuk(sayfa):
        s = gercek(sayfa)
        s[3][sutun] = deger
        return s
    monkeypatch.setattr(osym, "sayfa_satirlari", bozuk)
    with pytest.raises(osym.OsymHatasi):
        osym.tablo_oku((F / "tablo-ortaogretim.pdf").read_bytes(), "ortaogretim")


def test_atlanan_satir_hata_verir(monkeypatch):
    gercek = osym.sayfa_satirlari
    monkeypatch.setattr(osym, "sayfa_satirlari", lambda p: gercek(p)[:-1])
    with pytest.raises(osym.OsymHatasi, match="okunamayan satır"):
        osym.tablo_oku((F / "tablo-ortaogretim.pdf").read_bytes(), "ortaogretim")


def test_nitelik_kodlari_ve_bolumleri():
    ad, bolum = osym.nitelik_kodlari((F / "kod-lisans.pdf").read_bytes(), "lisans")
    assert ad["4001"] == "Herhangi bir lisans programından mezun olmak."
    assert bolum["4001"] == set()
    assert bolum["4010"] == {"8343", "4211"}
    ad, bolum = osym.nitelik_kodlari((F / "kod-ortaogretim.pdf").read_bytes(), "ortaogretim")
    assert ad["2003"].startswith("Ortaöğretim Kurumlarının Adalet Alanı")
    assert bolum["2003"] == {"6001", "6008", "6332"}  # aynı kodun satırları birleşir


class _Yanit:
    headers = {"ETag": "x"}

    def __init__(self, icerik=b""):
        self.content = icerik


def _site(monkeypatch, html):
    istek = []

    def getir(_s, url, method="GET", **_):
        istek.append((method, url))
        return _Yanit(html if url == osym.ANA else b"pdf")
    monkeypatch.setattr(osym, "getir", getir)
    monkeypatch.setattr(osym, "coz", lambda t, pdf: {**t, "kadrolar": [1]})
    return istek


def test_belge_degismediyse_yeniden_indirilmez(monkeypatch):
    istek = _site(monkeypatch, (F / "ana.html").read_bytes())
    ilk = osym.topla(None, None, "2026-12-21T14:00")
    assert sum(m == "GET" for m, _ in istek) == 11  # ana sayfa + 10 belge
    istek.clear()
    assert osym.topla(None, ilk, "2026-12-21T15:00") == ilk
    assert [u for m, u in istek if m == "GET"] == [osym.ANA]


def test_tercih_bitince_none_erken_kalkarsa_hata(monkeypatch):
    monkeypatch.setattr(osym.time, "sleep", lambda _: None)
    _site(monkeypatch, (F / "ana.html").read_bytes())
    ilk = osym.topla(None, None, "2026-12-21T14:00")
    assert osym.topla(None, ilk, "2026-12-25T00:00") is None
    _site(monkeypatch, b"<html></html>")
    assert osym.topla(None, ilk, "2026-12-25T00:00") is None
    with pytest.raises(osym.OsymHatasi):
        osym.topla(None, ilk, "2026-12-22T00:00")


V = {"donem": "KPSS-2026/2", "baslangic": "2026-12-17T14:45", "bitis": "2026-12-24T23:59", "kadrolar": [1, 2]}


def test_adim_durumu():
    yaz, d = osym_adimi(lambda _: V, None, None, SIMDI)
    assert yaz == V and d["acik"] and d["ok"] and d["adet"] == 2
    assert osym_adimi(lambda _: V, V, d, SIMDI)[0] is None  # değişmedi: dosya yazılmaz
    assert osym_adimi(lambda _: None, V, d, SIMDI)[1]["acik"] is False


def test_adim_hatasinda_eski_kadrolar_tercih_bitene_kadar_durur():
    def hata(_):
        raise RuntimeError("site kapalı")
    yaz, d = osym_adimi(hata, V, {"son_basari": "önce"}, SIMDI)
    assert yaz is None and d["acik"] and not d["ok"] and d["son_basari"] == "önce"
    gec = datetime.fromisoformat("2026-12-25T00:30:00+03:00")
    assert osym_adimi(hata, V, None, gec)[1]["acik"] is False


def test_denetim_duz_metinle_karsilastirir():
    from pypdf import PdfReader
    metin = [p.extract_text() for p in PdfReader(F / "tablo-ortaogretim.pdf").pages]
    kadrolar = _tablo("ortaogretim")
    assert kontrol_osym(kadrolar, metin) == []
    assert kontrol_osym([{**kadrolar[0], "adet": 99}, *kadrolar[1:]], metin)
    assert kontrol_osym(kadrolar[1:], metin)


def test_ana_sayfa_bir_kez_baska_sayfa_verirse_yeniden_bakilir(monkeypatch):
    """osym.gov.tr ara sıra hosgeldiniz.html'e yönlendiriyor."""
    monkeypatch.setattr(osym.time, "sleep", lambda _: None)
    ana = (F / "ana.html").read_bytes()
    _site(monkeypatch, ana)
    ilk = osym.topla(None, None, "2026-12-21T14:00")
    sayfalar = [b"<html>hosgeldiniz</html>", ana]
    asil = osym.getir
    monkeypatch.setattr(osym, "getir", lambda s, url, *a, **k: type("R", (), {"content": sayfalar.pop(0)})
                        if url == osym.ANA else asil(s, url, *a, **k))
    assert osym.topla(None, ilk, "2026-12-21T15:00") == ilk
    assert not sayfalar
