from toplayici.model import ISKUR, KAMUILAN, KARIYER, Ilan
from toplayici.tur import tur_bul


def _i(baslik, kaynak=KAMUILAN, kategori=""):
    return Ilan(kaynak=kaynak, kaynak_id="x", kurum="K", baslik=baslik,
                link="https://a/", kategori_ham=kategori)


def test_isci():
    assert tur_bul(_i("Temizlik Görevlisi", kaynak=ISKUR)) == "isci"
    assert tur_bul(_i("2 SÜREKLİ İŞÇİ ALACAK")) == "isci"
    assert tur_bul(_i("5 SüREKLİ İŞÇİ ALACAK")) == "isci"


def test_akademik():
    assert tur_bul(_i("23 ÖĞRETİM ÜYESİ ALACAK")) == "akademik"
    assert tur_bul(_i("4 ÖĞRETİM ELEMANI ALACAK")) == "akademik"


def test_sozlesmeli():
    assert tur_bul(_i("10 SÖZLEŞMELİ PERSONEL ALACAK")) == "sozlesmeli"
    assert tur_bul(_i("Sözleşmeli Avukat", kaynak=KARIYER,
                      kategori="Sözleşmeli Personel İlanları")) == "sozlesmeli"


def test_memur():
    assert tur_bul(_i("36 ZABITA MEMURU ALACAK")) == "memur"
    assert tur_bul(_i("40 DEVLET GELİR UZMAN YARDIMCISI ALACAK")) == "memur"
    assert tur_bul(_i("3 MÜFETTİŞ YARDIMCISI ALACAK")) == "memur"
    assert tur_bul(_i("Rekabet Uzman Yardımcısı", kaynak=KARIYER,
                      kategori="A Grubu Memur (Kariyer Meslek)")) == "memur"


def test_diger():
    assert tur_bul(_i("4 ALACAK")) == "diger"


def test_iptal_duzeltme_sonuc_duyurudur():
    assert tur_bul(_i("ÖĞRETİM ÜYESİ İPTAL İLANI")) == "duyuru"
    assert tur_bul(_i("DÜZELTME İLANI")) == "duyuru"
    assert tur_bul(_i("Düzeltme İlanı ( Yeditepe Üniversitesi Rektörlüğü )")) == "duyuru"
    assert tur_bul(_i("SÖZLEŞMELİ PERSONEL SINAV SONUÇ İLANI")) == "duyuru"
    # Başvuru alan sınav duyuruları duyuru değildir.
    assert tur_bul(_i("MÜFETTİŞ YARDIMCILIĞI GİRİŞ SINAVI DUYURUSU")) == "memur"


def test_kisitlama_basliktan():
    from toplayici.tur import kisitlama_bul
    assert kisitlama_bul(_i("7 ENGELLİ VE 6 ESKİ HÜKÜMLÜ İŞÇİ ALACAK")) == "kisitli"
    assert kisitlama_bul(_i("3 ENGELLİ PERSONEL ALACAK")) == "engelli"
    assert kisitlama_bul(_i("EKPSS İLE 5 MEMUR ALACAK")) == "engelli"
    assert kisitlama_bul(_i("2 ESKİ HÜKÜMLÜ İŞÇİ ALACAK")) == "eski_hukumlu"
    assert kisitlama_bul(_i("10 SÖZLEŞMELİ PERSONEL ALACAK")) == ""
    hazir = _i("Temizlik Görevlisi", kaynak=ISKUR)
    hazir.kisitlama = "eski_hukumlu"
    assert kisitlama_bul(hazir) == "eski_hukumlu"
