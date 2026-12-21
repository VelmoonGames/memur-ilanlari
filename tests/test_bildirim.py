import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest
import requests

from toplayici import bildirim as b

KOK = Path(__file__).resolve().parent.parent
GUN = datetime.fromisoformat("2026-12-21T12:00:00+03:00")
S = b.SITE


def ilan(no, **o):
    return {"kurum": f"KURUM {no}", "baslik": "Memur", "sehir": None, "bitis": "2026-12-30", "tarih_ham": "",
            "kategori_ham": "", "tur": "memur", "kisitlama": "", "adet": 1, "link": f"https://x.gov.tr/{no}",
            "link_kalici": True, "kaynaklar": [{"kaynak": "iskur", "anahtar": f"iskur:{no}"}], "sartlar": None, **o}


class Posta:
    def __init__(self, bozuk=False):
        self.giden, self.bozuk = [], bozuk

    def __call__(self, kanal, mesaj):
        if self.bozuk:
            raise requests.ConnectionError
        self.giden.append(mesaj)


def basliklar(p):
    return [m["title"] for m in p.giden]


@pytest.fixture
def yol(tmp_path):
    return tmp_path / "bildirim.json"


def test_yalniz_ekledikten_sonra_cikan_ve_bir_kez_gider(yol):
    p = Posta()
    kisi, adet = b.ekle("Ali", S, {"ilanlar": [ilan(1)]}, GUN, yol, p)
    assert adet == 1 and p.giden.pop()["title"] == "Bildirimler açık"
    veri = {"ilanlar": [ilan(1), ilan(2), ilan(3, tur="akademik")]}
    b.gonder(veri, GUN, yol, p)
    b.gonder(veri, GUN, yol, p)
    assert basliklar(p) == ["Yeni ilan: KURUM 2"]
    # aynı ilan ikinci sitede de çıkıp birleşirse yeniden gitmez
    ikili = ilan(2, kaynaklar=[{"kaynak": "kamuilan", "anahtar": "kamuilan:9"}, {"kaynak": "iskur", "anahtar": "iskur:2"}])
    b.gonder({"ilanlar": [ikili]}, GUN, yol, p)
    assert len(p.giden) == 1


def test_gonderilemeyen_sonra_yeniden_denenir(yol):
    b.ekle("Ali", S, {"ilanlar": []}, GUN, yol, Posta())
    b.gonder({"ilanlar": [ilan(1)]}, GUN, yol, Posta(bozuk=True))
    p = Posta()
    b.gonder({"ilanlar": [ilan(1)]}, GUN, yol, p)
    assert basliklar(p) == ["Yeni ilan: KURUM 1"]


def test_gece_susar_sabah_gonderir(yol):
    b.ekle("Ali", S, {"ilanlar": []}, GUN, yol, Posta())
    p = Posta()
    for saat in (23, 3, 7):
        b.gonder({"ilanlar": [ilan(1)]}, GUN.replace(hour=saat), yol, p)
    assert not p.giden
    b.gonder({"ilanlar": [ilan(1)]}, GUN.replace(hour=8), yol, p)
    assert len(p.giden) == 1


def test_cok_ilan_tek_mesaj(yol):
    b.ekle("Ali", S, {"ilanlar": []}, GUN, yol, Posta())
    p = Posta()
    b.gonder({"ilanlar": [ilan(n) for n in range(40)]}, GUN, yol, p)
    b.gonder({"ilanlar": [ilan(n) for n in range(40)]}, GUN, yol, p)
    assert basliklar(p) == ["40 yeni ilan var"]
    assert "28 ilan daha" in p.giden[0]["message"] and len(p.giden[0]["message"].encode()) < 4096


def test_tercih_acilinca_bir_kez(yol):
    b.ekle("Ali", S, {"ilanlar": []}, GUN, yol, Posta())
    veri = {"ilanlar": [], "osym": {"acik": True, "donem": "KPSS-2027/1", "adet": 5, "bitis": "2027-07-09T23:59"}}
    p = Posta()
    b.gonder(veri, GUN, yol, p)
    b.gonder(veri, GUN, yol, p)
    assert basliklar(p) == ["KPSS-2027/1 tercihleri açıldı"]


def test_kisisel_bilgi_gonderilmez(yol):
    p = Posta()
    b.ekle("Ayşe Teyze", S + "?ogrenim=onlisans&kpss=62.5&sehir=ANKARA", {"ilanlar": []}, GUN, yol, p)
    b.gonder({"ilanlar": [ilan(1, sehir="ANKARA", link_kalici=False)]}, GUN, yol, p)
    metin = json.dumps(p.giden, ensure_ascii=False)
    assert len(p.giden) == 2 and not any(x in metin for x in ("Ayşe", "62", "onlisans"))


def test_mesajdaki_site_baglantisi_ilani_gosterir():
    """Akademik / kısıtlı ilanlar sayfada varsayılan gizlidir; bağlantı onları da açmalı."""
    i = ilan(1, kurum="A & B", tur="akademik", kisitlama="engelli", link_kalici=False)
    f = b.filtre_oku(b.mesajlar([i])[0]["click"])
    assert b.uygun(i, f, "2026-12-21", "12:00")


@pytest.mark.parametrize("link", ["https://example.com/?q=a", S + "?sekme=tercih", "merhaba"])
def test_yanlis_baglanti_kabul_edilmez(link):
    with pytest.raises(ValueError):
        b.filtre_oku(link)


FILTRELER = ["", "?q=%C4%B0zmir", "?q=memur+ankara", "?sehir=ANKARA", "?sehir=%C4%B0STANBUL&kisitli=1", "?ogrenim=onlisans&kpss=62.5",
             "?ogrenim=lisans&kpss=abc", "?kpssyok=1", "?belge=ehliyet", "?kaynak=kamuilan&tur=akademik,duyuru", "?tur=isci&ogrenim=ilkogretim",
             "?kisitli=1&kpss=70", "?belge=bilgisayar&ogrenim=ortaogretim&sehir=KONYA", "?q=%C5%9Fof%C3%B6r"]


@pytest.mark.skipif(not shutil.which("node"), reason="node yok")
def test_sayfadaki_filtreyle_ayni_sonuc(tmp_path):
    """Yayındaki gerçek ilanlarda bildirim filtresi ile docs/app.js aynı ilanları seçmeli."""
    veri = json.loads((KOK / "docs" / "data" / "ilanlar.json").read_text(encoding="utf-8"))
    kod = tmp_path / "karsilastir.mjs"
    kod.write_text(f"""
import {{ readFileSync }} from "node:fs";
import {{ filtrele, filtreUrlden, varsayilanFiltre }} from "{(KOK / 'docs' / 'app.js').as_uri()}";
const veri = JSON.parse(readFileSync(process.argv[2], "utf8"));
console.log(JSON.stringify(JSON.parse(process.argv[3]).map(([s, bugun, saat]) =>
  filtrele(veri.ilanlar, filtreUrlden({{ ...varsayilanFiltre(), bugun, saat }}, s)).map((i) => i.id).sort())));
""", encoding="utf-8")
    zaman = [(veri["guncelleme"][:10], "10:00"), (veri["guncelleme"][:10], "18:30"), ("2026-01-01", "12:00")]
    durumlar = [[s, *z] for s in FILTRELER for z in zaman]
    r = subprocess.run(["node", str(kod), str(KOK / "docs" / "data" / "ilanlar.json"), json.dumps(durumlar)],
                       capture_output=True, text=True, encoding="utf-8", check=True)
    for (s, bugun, saat), sayfa in zip(durumlar, json.loads(r.stdout), strict=True):
        f = b.filtre_oku(S + s)
        assert sorted(i["id"] for i in veri["ilanlar"] if b.uygun(i, f, bugun, saat)) == sayfa, (s, bugun, saat)
