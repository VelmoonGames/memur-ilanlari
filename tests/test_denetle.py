from datetime import date

from tests.conftest import BUGUN
from toplayici.denetle import kontrol_iskur, kontrol_kamuilan, kontrol_kariyer
from toplayici.kaynaklar import iskur, kamuilan, kariyer


def test_kamuilan_dogru_kayit_sorunsuz_yanlis_tarih_yakalanir(oku):
    ham = oku("kamuilan_liste.html")
    kayitlar = [i.to_dict() for i in kamuilan.parse(ham, BUGUN)]
    assert kontrol_kamuilan(kayitlar, ham) == []
    kayitlar[0]["bitis"] = "2026-12-31"
    sorun = kontrol_kamuilan(kayitlar, ham)
    assert len(sorun) == 1 and kayitlar[0]["kurum"] in sorun[0]


def test_kariyer_yanlis_link_yakalanir(oku):
    ham = oku("kariyer_isealim.json")
    kayitlar = [i.to_dict() for i in kariyer.parse(ham, BUGUN)]
    assert kontrol_kariyer(kayitlar, ham) == []
    kayitlar[1]["link"] = "https://kariyerkapisi.gov.tr/IlanDetay?i=" + kayitlar[0]["kaynak_id"]
    assert len(kontrol_kariyer(kayitlar, ham)) == 1


def test_kariyer_yanlis_bitis_yakalanir(oku):
    ham = oku("kariyer_isealim.json")
    kayitlar = [i.to_dict() for i in kariyer.parse(ham, BUGUN)]
    kayitlar[0]["bitis"] = "2026-12-10"
    assert len(kontrol_kariyer(kayitlar, ham)) == 1


def test_iskur_yanlis_tarih_yakalanir(oku):
    ham = oku("iskur_kamu_sayfa1.html") + oku("iskur_kamu_sayfa2.html")
    kayitlar = [i.to_dict() for i in iskur.parse(oku("iskur_kamu_sayfa1.html"), BUGUN)]
    assert kontrol_iskur(kayitlar, ham) == []
    kayitlar[0]["bitis"] = "2026-12-15"
    assert len(kontrol_iskur(kayitlar, ham)) == 1


def test_kaynakta_olmayan_ilan_yakalanir(oku):
    ham = oku("iskur_kamu_sayfa1.html")
    kayit = {"kaynak": "iskur", "kaynak_id": "99999999999", "kurum": "X", "baslik": "Y",
             "bitis": "2026-12-14", "link": "https://esube.iskur.gov.tr/Istihdam/AcikIsIlanDetay.aspx?uiID=99999999999"}
    assert len(kontrol_iskur([kayit], ham)) == 1


def test_iskur_link_kaynaktakiyle_ayni_olmali(oku):
    ham = oku("iskur_kamu_sayfa1.html").replace("uiID=00009931228", "uiID=KOD%3d%3d")
    kayitlar = [i.to_dict() for i in iskur.parse(ham, BUGUN)]
    assert kontrol_iskur(kayitlar, ham) == []
    k = next(k for k in kayitlar if k["kaynak_id"] == "00009931228")
    k["link"] = "https://esube.iskur.gov.tr/Istihdam/AcikIsIlanDetay.aspx?uiID=00009931228"
    assert len(kontrol_iskur(kayitlar, ham)) == 1
