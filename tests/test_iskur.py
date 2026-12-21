from datetime import date as d

from toplayici.kaynaklar import iskur
from tests.conftest import BUGUN


def _hepsi(oku):
    return (iskur.parse(oku("iskur_kamu_sayfa1.html"), BUGUN)
            + iskur.parse(oku("iskur_kamu_sayfa2.html"), BUGUN))


def test_sayilar(oku):
    assert len(iskur.parse(oku("iskur_kamu_sayfa1.html"), BUGUN)) == 15
    assert len(iskur.parse(oku("iskur_kamu_sayfa2.html"), BUGUN)) == 10
    assert len({i.kaynak_id for i in _hepsi(oku)}) == 25  # site "Toplam Kayıt: 25" diyor


def test_ilk_ilan(oku):
    i = [x for x in _hepsi(oku) if x.kaynak_id == "00009931228"][0]
    assert i.baslik == "Temizlik Görevlisi"
    assert i.kurum == "BURDUR İL SAĞLIK MÜDÜRLÜĞÜ DÖNER SERMAYE İŞLETMESİ"
    assert i.sehir == "BURDUR"
    assert i.bitis == d(2026, 12, 14)
    assert i.adet == 5
    assert i.link == "https://esube.iskur.gov.tr/Istihdam/AcikIsIlanDetay.aspx?uiID=00009931228"
    assert i.kisitlama == "eski_hukumlu"
    assert "İl Geneli Başvuru (BURDUR / BURDUR MERKEZ)" in i.kategori_ham
    assert "Kamu / Daimi / Tam Zamanlı" in i.kategori_ham


def test_kisitlama_sayilari(oku):
    from collections import Counter
    c = Counter(i.kisitlama for i in _hepsi(oku))
    assert c == Counter({"": 11, "eski_hukumlu": 8, "engelli": 6})


def test_sonraki_sayfa(oku):
    assert iskur.sonraki_hedef(oku("iskur_kamu_sayfa1.html")) == "ctl04$ctlDataPagerDetay$btnNext"
    assert iskur.sonraki_hedef(oku("iskur_kamu_sayfa2.html")) is None


def test_bos_sonuc():
    assert iskur.parse("<html><body>Aradığınız kriterlere uygun kayıt bulunamadı.</body></html>", BUGUN) == []


def test_kamu_olmayan_satir_alinmaz(oku):
    import re
    ham = oku("iskur_kamu_sayfa1.html")
    bozuk = re.sub(r'(ctl02_ctlIsverenTurDL">)Kamu(</span>)', r"\1Özel\2", ham, count=1)
    assert bozuk != ham
    ilanlar = iskur.parse(bozuk, BUGUN)
    assert len(ilanlar) == 14
    assert "00009931228" not in {i.kaynak_id for i in ilanlar}


def test_hic_kamu_satiri_yoksa_hata(oku):
    import pytest
    ham = oku("iskur_kamu_sayfa1.html").replace('ctlIsverenTurDL">Kamu<', 'ctlIsverenTurDL">Özel<')
    with pytest.raises(ValueError, match="Kamu"):
        iskur.parse(ham, BUGUN)


KOD = "XSYw8B1ScgsWThpLh8GFFw%3d%3d"


def test_sifreli_link_kaynaktan_alinir(oku):
    # İŞKUR 2026-12'de linklerde ilan no yerine şifreli koda geçti; no ile kurulan link 404 veriyor.
    ham = oku("iskur_kamu_sayfa1.html").replace("uiID=00009931228", f"uiID={KOD}")
    i = next(x for x in iskur.parse(ham, BUGUN) if x.kaynak_id == "00009931228")
    assert i.link == f"https://esube.iskur.gov.tr/Istihdam/AcikIsIlanDetay.aspx?uiID={KOD}"
    assert i.link_kalici


def test_taninmayan_link_listeye_yonlendirir(oku):
    # Link beklenen biçimde değilse uydurma link yerine arama sayfası + "ilanı bulun" notu.
    ham = oku("iskur_kamu_sayfa1.html").replace(
        "http://esube.iskur.gov.tr/Istihdam/AcikIsIlanDetay.aspx?uiID=00009931228", "http://baska.example/x")
    i = next(x for x in iskur.parse(ham, BUGUN) if x.kaynak_id == "00009931228")
    assert i.link == iskur.URL
    assert not i.link_kalici
