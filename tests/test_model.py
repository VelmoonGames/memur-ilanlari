from datetime import date
from toplayici.model import Ilan, KAMUILAN


def ornek():
    return Ilan(kaynak=KAMUILAN, kaynak_id="abc", kurum="MUNZUR ÜNİVERSİTESİ",
                baslik="10 SÖZLEŞMELİ PERSONEL ALACAK", link="https://kamuilan.sbb.gov.tr/",
                baslangic=date(2026, 12, 9), bitis=date(2026, 12, 23),
                tarih_ham="9 Aralık - 23 Aralık", adet=10, link_kalici=False)


def test_anahtar():
    assert ornek().anahtar == "kamuilan:abc"


def test_dict_gidis_donus():
    i = ornek()
    d = i.to_dict()
    assert d["bitis"] == "2026-12-23"
    assert d["link_kalici"] is False
    assert Ilan.from_dict(d) == i


def test_tarihsiz_dict():
    i = Ilan(kaynak=KAMUILAN, kaynak_id="x", kurum="K", baslik="B", link="https://a/")
    d = i.to_dict()
    assert d["bitis"] is None and d["baslangic"] is None
    assert Ilan.from_dict(d) == i
