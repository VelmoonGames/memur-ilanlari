from datetime import date as d

from toplayici.kaynaklar import kariyer
from tests.conftest import BUGUN


def test_sayi_ve_suresi_gecen_yok(oku):
    ilanlar = kariyer.parse(oku("kariyer_isealim.json"), BUGUN)
    assert len(ilanlar) == 35  # 36 kayıttan 1i yurt dışı eğitim duyurusu
    assert all(i.bitis is None or i.bitis >= BUGUN for i in ilanlar)
    # ertesi gün bugün bitenler düşer
    yarin = kariyer.parse(oku("kariyer_isealim.json"), d(2026, 12, 10))
    assert len(yarin) < 35


def test_basvurulu_ilan_linki(oku):
    i = [x for x in kariyer.parse(oku("kariyer_isealim.json"), BUGUN)
         if x.kaynak_id == "01a31fb6-9c44-4e45-9d17-f47f7ed2e8bd"][0]
    assert i.link == "https://kariyerkapisi.gov.tr/IlanDetay?i=01a31fb6-9c44-4e45-9d17-f47f7ed2e8bd"
    assert i.kurum == "GELİR İDARESİ BAŞKANLIĞI"
    assert i.baslik == "SÖZLEŞMELİ DESTEK PERSONELİ (HİZMETLİ)"  # "KURUM - " öneki atılır
    assert (i.baslangic, i.bitis) == (d(2026, 12, 2), d(2026, 12, 9))
    assert i.kategori_ham == "Sözleşmeli Personel İlanları"
    assert i.link_kalici is True


def test_duyuru_ilani_dis_linke_gider(oku):
    i = [x for x in kariyer.parse(oku("kariyer_isealim.json"), BUGUN)
         if x.kaynak_id == "667b7787-181b-4063-af99-0f8f07ba1293"][0]
    assert i.link == "https://www.turkiye.gov.tr/icisleri-bakanligi-personel-sinav-basvurusu"
    assert i.bitis == d(2026, 12, 11)


def test_linkler_https(oku):
    for i in kariyer.parse(oku("kariyer_isealim.json"), BUGUN):
        assert i.link.startswith("https://")


def test_yurt_disi_egitim_duyurulari_alinmaz(oku):
    # Mevcut personeli yurt dışı eğitime gönderme duyurusu: iş ilanı değil.
    ilanlar = kariyer.parse(oku("kariyer_isealim.json"), BUGUN)
    assert all(i.kategori_ham != "Yurt Dışı Eğitim İlanları" for i in ilanlar)
