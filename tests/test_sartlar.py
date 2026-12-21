import pytest

from toplayici.sartlar import EKSIK_SAYFA, birlesik, cikar

DOLGU = " Başvuru yapacak adaylar ilan metnini okumak ve sınav takvimini izlemek zorundadır." * 14


def s(metin, baslik="5 SÖZLEŞMELİ PERSONEL ALACAK", kaynak="kariyerkapisi"):
    return cikar(kaynak, baslik, metin + DOLGU)


def kpss(metin):
    return s(metin)["kpss"]


def puan(a, b=None):
    return {"durum": "puan", "min": a, "max": b or a}


@pytest.mark.parametrize("metin,beklenen", [
    ("2026 KPSS P3 puan türünden 70 ve üzeri puan almış olmak.", puan(70)),
    ("KPSS P94 Puan Türünde En az 60 Puan almış olmak.", puan(60)),
    ("KPSS P19, KPSS P24, KPSS P28 veya KPSS P41 puan türlerinin herhangi birinden en az 80 (seksen) puan almaları", puan(80)),
    ("KPSS (B) Grubu için KPSSP3 puan türünden asgari 70 (Yetmiş) ve daha yukarı puan almak. "
     "KPSS (B) Grubu için KPSSP94 puan türünden asgari 60 (altmış) ve daha yukarı puan almak", puan(60, 70)),
    ("2026 Yılı Kamu Personeli Seçme Sınavından En Az Altmış (60) Puan Almış Olmak", puan(60)),
    ("Kamu Personel Seçme Sınavından (KPSS), tabloda belirtilen puan türlerinin herhangi birinden en az 80 (Seksen) "
     "puana sahip olmak. Hukuk P5, İktisat P14", puan(80)),
    ("KPSS Puan Türü KPSS Taban Puanı 1 Zabıta Memuru GİH 10 P94 65 2 Zabıta Memuru GİH 9 P93 70", puan(65, 70)),
])
def test_kpss_taban(metin, beklenen):
    assert kpss(metin) == beklenen


def test_baska_sinav_puani_kpss_sanilmaz():
    assert kpss("KPSS P3 puanı esas alınır. Sözlü sınavda en az 70 puan almak. YDS'den en az 60 puan almak.") == {"durum": "var"}
    assert kpss("KPSS P3 puanı esas alınır; adayın KPSS puanı ile giriş sınavı ortalamasının en az 70 puan olması") == {"durum": "var"}


def test_tabani_yazmayan_kadro_varsa_puan_verilmez():
    assert kpss("Lisans için KPSS P3, ortaöğretim için KPSS P94 esas alınacaktır. KPSS P3 puan türünden en az 70 puan almak") == {"durum": "var"}


def test_kpss_gecmiyorsa_ve_aranmiyorsa_yok():
    assert kpss("Gemi adamı alınacaktır.") == {"durum": "yok"}
    assert kpss("Kamu Personel Seçme Sınavı (KPSS) puanı aranmayacaktır.") == {"durum": "yok"}
    assert kpss("KPSS puanı aranmaksızın Mimar (1); avukat için KPSS P3 puan türünden en az 70 puan almak") is None


def test_gerekmektedir_gerekmez_degildir():
    assert kpss("KPSS (B) grubu puan türüne sahip olması gerekmektedir.") == {"durum": "var"}


def test_kpss_olmayan_da_basvurabilir():
    assert kpss("KPSS puanı olmayan veya belge ibraz etmeyen adayın KPSS puanı 70 (yetmiş) olarak dikkate alınır.") == {"durum": "istege"}


def test_ogrenim_serbest_metin():
    assert s("Makine Mühendisliği lisans programından mezun olmak.")["ogrenim"] == ["lisans"]
    assert s("Makine önlisans programından mezun olmak.")["ogrenim"] == ["onlisans"]
    assert s("Lise ve dengi okul mezunu olmak.")["ogrenim"] == ["ortaogretim"]
    assert s("Hiçbir öğrenim bilgisi yok.")["ogrenim"] is None


def test_olmamasi_istenen_ogrenim_aranan_sanilmaz():
    assert s("Ortaöğretim mezunu olmak ve herhangi bir lisans ve/veya önlisans mezuniyeti bulunmamak")["ogrenim"] == ["ortaogretim"]


def test_ogretim_uyesi_lisansustu():
    assert cikar("kamuilan", "6 ÖĞRETİM ÜYESİ ALACAK", None)["ogrenim"] == ["lisansustu"]


def test_okunamayan_metin_sart_uydurmaz():
    assert cikar("kamuilan", "4 PERSONEL ALACAK", None) is None
    assert cikar("kamuilan", "4 PERSONEL ALACAK", "Rektörlükten: ilan") is None
    assert cikar("kamuilan", "4 PERSONEL ALACAK", "/0/1 /2 /3 /i255 /5 " * 200) is None
    e = s(f"KPSS P3 puan türünden en az 70 puan. Lisans mezunu olmak. {EKSIK_SAYFA}")
    assert e["ogrenim"] is None and e["belgeler"] is None and e["kpss"] == {"durum": "var"}


def test_osym_yerlestirme_kpss_ister():
    assert cikar("kariyerkapisi", "ÖSYM MERKEZİ YERLEŞTİRME DUYURUSU", None)["kpss"] == {"durum": "var"}


ISKUR = ("A) Sınava Tabi 3) yayımlandığı anda geçerli KPSS puan türünden en az 60 puan almış olan. mesleki belge "
         "yasal işlem yapma hakları saklıdır. B sınıfı sürücü belgesi. Öğrenim ve Kişisel Bilgiler {} × İlan Geri Bildirim")


def test_iskur():
    x = cikar("iskur", "", ISKUR.format("Genel Bölüm Adı Öğrenim Seviyesi MAKİNE Önlisans ELEKTRİK Lisans"))
    assert x == {"ogrenim": ["onlisans", "lisans"], "ogrenim_kesin": True, "kpss": puan(60), "belgeler": ["ehliyet"]}
    x = cikar("iskur", "", ISKUR.format("En Az Öğrenim Seviyesi : İlköğretim En Fazla Öğrenim Seviyesi : Önlisans").replace("KPSS", "X"))
    assert x["ogrenim"] == ["ilkogretim", "ortaogretim", "onlisans"] and x["kpss"] == {"durum": "yok"}
    x = cikar("iskur", "", ISKUR.format("En Az Öğrenim Seviyesi : Lisans En Fazla Öğrenim Seviyesi : Doktora"))
    assert x["ogrenim"] == ["lisans", "lisansustu"]


def test_birlesik_en_genis_yorum():
    a = {"ogrenim": ["lisans"], "ogrenim_kesin": False, "kpss": puan(70), "belgeler": []}
    b = {"ogrenim": ["onlisans"], "ogrenim_kesin": False, "kpss": puan(60), "belgeler": ["dil"]}
    assert birlesik([a, b]) == {"ogrenim": ["onlisans", "lisans"], "ogrenim_kesin": False, "kpss": puan(60, 70), "belgeler": ["dil"]}
    assert birlesik([a, {**b, "kpss": {"durum": "yok"}}])["kpss"] is None
    assert birlesik([None, a]) == a
    assert birlesik([None]) is None


def test_kimlik_olarak_surucu_belgesi_sart_degildir():
    assert s("Sınava kimlik kartı veya sürücü belgesi ile gelinir. Medeni hakları kullanma ehliyetine sahip olmak.")["belgeler"] == []
    assert s("En az B sınıfı sürücü belgesine sahip olmak.")["belgeler"] == ["ehliyet"]


def test_en_az_lise_ust_duzeyleri_de_kapsar():
    assert s("En az lise ve dengi okul mezunu olmak.")["ogrenim"] == ["ortaogretim", "onlisans", "lisans"]
    assert s("En az ilköğretim okulu mezunu olmak.")["ogrenim"] == ["ilkogretim", "ortaogretim", "onlisans", "lisans"]
