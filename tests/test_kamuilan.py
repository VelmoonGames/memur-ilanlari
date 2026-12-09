from datetime import date as d

from toplayici.kaynaklar import kamuilan
from tests.conftest import BUGUN


def _bul(ilanlar, kurum, baslik_parca):
    s = [i for i in ilanlar if i.kurum == kurum and baslik_parca in i.baslik]
    assert len(s) == 1, s
    return s[0]


def test_sayi_ve_tekillik(oku):
    ilanlar = kamuilan.parse(oku("kamuilan_liste.html"), BUGUN)
    assert len(ilanlar) == 112  # manşetteki 39 ilan zaman tünelinde de var
    assert len({i.kaynak_id for i in ilanlar}) == 112


def test_bilinen_ilanlar(oku):
    ilanlar = kamuilan.parse(oku("kamuilan_liste.html"), BUGUN)
    m = _bul(ilanlar, "MUNZUR ÜNİVERSİTESİ", "SÖZLEŞMELİ PERSONEL")
    assert m.baslik == "10 SÖZLEŞMELİ PERSONEL ALACAK"
    assert (m.baslangic, m.bitis) == (d(2026, 12, 9), d(2026, 12, 23))
    assert m.tarih_ham == "9 Aralık - 23 Aralık"
    assert m.adet == 10
    g = _bul(ilanlar, "GELİR İDARESİ BAŞKANLIĞI", "DEVLET GELİR UZMAN")
    assert (g.baslangic, g.bitis) == (d(2027, 1, 13), d(2027, 1, 20))
    assert g.adet == 40
    i = _bul(ilanlar, "İÇİŞLERİ BAKANLIĞI", "1170")
    assert i.bitis == d(2026, 12, 11)


def test_link_kalici_degil_ana_sayfaya_gider(oku):
    for i in kamuilan.parse(oku("kamuilan_liste.html"), BUGUN):
        assert i.link == "https://kamuilan.sbb.gov.tr/"
        assert i.link_kalici is False
        assert i.kaynak == "kamuilan"


def test_kimlik_kararli(oku):
    a = {i.kaynak_id for i in kamuilan.parse(oku("kamuilan_liste.html"), BUGUN)}
    b = {i.kaynak_id for i in kamuilan.parse(oku("kamuilan_liste.html"), BUGUN)}
    assert a == b


def test_bos_sayfa_bos_liste():
    assert kamuilan.parse("<html><body>bakım</body></html>", BUGUN) == []
