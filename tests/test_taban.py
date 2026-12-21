import pytest

from toplayici.kaynaklar.osym import OsymHatasi
from toplayici.taban import bagla, ogrenim, puan_oku

METIN = """Program Kodu Program Adı Kadro Ünvanı
301017836 YÜKSEKÖĞRETİM KURULU BAŞKANLIĞI / ANKARA / MERKEZ MEMUR 2 2 0 81,58886 83,74972
KPSS-2026/1 Bazı Kamu Kurum ve Kuruluşlarının Kadro ve Pozisyonlarına
301017843 YÜKSEKÖĞRETİM KURULU BAŞKANLIĞI / ANKARA / MERKEZ BİLGİSAYAR
İŞLETMENİ 1 0 1 -- --
"""


def kadro(**o):
    return {"kod": "301017836", "kurum": "YÜKSEKÖĞRETİM KURULU", "il": "ANKARA", "unvan": "MEMUR", "adet": 2, **o}


def ikinci():
    return kadro(kod="301017843", unvan="BİLGİSAYAR İŞLETMENİ", adet=1)


def test_puan_oku_dolu_ve_bos_kalan():
    p = puan_oku(METIN)
    assert (p["301017836"]["min"], p["301017836"]["max"], p["301017836"]["kontenjan"]) == (81.58886, 83.74972, 2)
    assert p["301017843"]["min"] is None


@pytest.mark.parametrize("satir", [
    "301017836 A / B / MERKEZ MEMUR 2 1 0 81,58886 83,74972",  # sayılar tutmuyor
    "301017836 A / B / MERKEZ MEMUR 1 1 0 -- --",
    "301017836 A / B / MERKEZ MEMUR 1 1 0 83,74972 81,58886",
    "301017836 A / B / MERKEZ MEMUR",
])
def test_puan_oku_bozuk_satirda_durur(satir):
    with pytest.raises(OsymHatasi):
        puan_oku(satir)


def test_bagla_kesik_kurum_adini_tamamlar():
    c = bagla([kadro(), ikinci()], puan_oku(METIN))
    assert [p["kurum"] for _, p in c] == ["YÜKSEKÖĞRETİM KURULU BAŞKANLIĞI"] * 2


@pytest.mark.parametrize("fark", [{"il": "İZMİR"}, {"unvan": "MÜHENDİS"}, {"adet": 3}, {"kurum": "SAYIŞTAY"}, {"kod": "301017850"}])
def test_bagla_uyusmazlikta_durur(fark):
    with pytest.raises(OsymHatasi):
        bagla([kadro(**fark), ikinci()], puan_oku(METIN))


def test_ogrenim_yalniz_duzeyin_kodlari():
    assert ogrenim(["6225", "3202", "3001", "1101"], "onlisans") == ["3001", "3202"]
