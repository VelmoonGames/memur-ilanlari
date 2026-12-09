from datetime import date as d

from toplayici.birlestir import birlestir
from toplayici.model import ISKUR, KAMUILAN, KARIYER, Ilan

GIB = "GELİR İDARESİ BAŞKANLIĞI"
SON = d(2026, 12, 9)


def _i(kaynak, kid, kurum, baslik, bitis=SON, link=None, **kw):
    kalici = kaynak != KAMUILAN
    return Ilan(kaynak=kaynak, kaynak_id=kid, kurum=kurum, baslik=baslik,
                link=link or (f"https://{kaynak}/{kid}" if kalici else "https://kamuilan.sbb.gov.tr/"),
                bitis=bitis, link_kalici=kalici, **kw)


def test_ayni_ilan_iki_kaynakta_birlesir():
    out = birlestir([
        _i(KAMUILAN, "k1", "T.C.DEVLET DEMİRYOLLARI İŞLETMESİ GENEL MÜDÜRLÜĞÜ",
           "3 MÜFETTİŞ YARDIMCISI ALACAK", bitis=d(2027, 1, 8), adet=3),
        _i(KARIYER, "g1", "TÜRKİYE CUMHURİYETİ DEVLET DEMİRYOLLARI İŞLETMESİ GENEL MÜDÜRLÜĞÜ",
           "MÜFETTİŞ YARDIMCILIĞI GİRİŞ SINAVI DUYURUSU", bitis=d(2027, 1, 8)),
    ])
    # "YARDIMCISI" ile "YARDIMCILIĞI" farklı kelime: emin olunamaz → birleşmez.
    assert len(out) == 2


def test_gercek_cift_birlesir_ve_kalici_link_once():
    out = birlestir([
        _i(KAMUILAN, "k1", "MERSİN ÜNİVERSİTESİ", "1 ADET SÖZLEŞMELİ BİLİŞİM PERSONELİ ALACAK",
           bitis=d(2026, 12, 10), adet=1, baslangic=d(2026, 11, 26)),
        _i(KARIYER, "g1", "MERSİN ÜNİVERSİTESİ REKTÖRLÜĞÜ",
           "1 ADET SÖZLEŞMELİ BİLİŞİM PERSONEL ALIM İLANI", bitis=d(2026, 12, 10)),
    ])
    assert len(out) == 1
    r = out[0]
    assert r["id"] == "kariyerkapisi:g1"
    assert r["link"] == "https://kariyerkapisi/g1"
    assert [k["kaynak"] for k in r["kaynaklar"]] == [KARIYER, KAMUILAN]
    assert r["adet"] == 1 and r["baslangic"] == "2026-11-26"  # eksikler diğerinden


def test_ayni_kurum_farkli_unvan_birlesmez():
    kamu = [_i(KAMUILAN, f"k{n}", GIB, b) for n, b in enumerate([
        "45 SÖZLEŞMELİ DESTEK PERSONELİ (HİZMETLİ) ALACAK",
        "27 SÖZLEŞMELİ DESTEK PERSONELİ (ŞOFÖR) ALACAK",
        "23 SÖZLEŞMELİ TEKNİKER ALACAK",
        "22 SÖZLEŞMELİ AVUKAT ALACAK",
        "21 SÖZLEŞMELİ KORUMA VE GÜVENLİK GÖREVLİSİ ALACAK"])]
    kariyer = [_i(KARIYER, f"g{n}", GIB, b) for n, b in enumerate([
        "SÖZLEŞMELİ DESTEK PERSONELİ (HİZMETLİ)",
        "SÖZLEŞMELİ DESTEK PERSONELİ (ŞOFÖR) GİRİŞ SINAVI",
        "SÖZLEŞMELİ TEKNİKER GİRİŞ SINAVI",
        "Sözleşmeli Avukat",
        "SÖZLEŞMELİ KORUMA VE GÜVENLİK GÖREVLİSİ"])]
    out = birlestir(kamu + kariyer)
    assert len(out) == 5  # her unvan kendi eşiyle, başkasıyla değil
    for r in out:
        assert len(r["kaynaklar"]) == 2
    hizmetli = [r for r in out if "HİZMETLİ" in r["baslik"]][0]
    assert {k["link"] for k in hizmetli["kaynaklar"]} == {"https://kariyerkapisi/g0", "https://kamuilan.sbb.gov.tr/"}


def test_bitis_yoksa_birlesmez():
    out = birlestir([_i(KAMUILAN, "k", "X ÜNİVERSİTESİ", "2 AVUKAT ALACAK", bitis=None),
                     _i(KARIYER, "g", "X ÜNİVERSİTESİ", "AVUKAT", bitis=None)])
    assert len(out) == 2


def test_farkli_bitis_birlesmez():
    out = birlestir([_i(KAMUILAN, "k", "X ÜNİVERSİTESİ", "2 AVUKAT ALACAK", bitis=d(2026, 12, 9)),
                     _i(KARIYER, "g", "X ÜNİVERSİTESİ", "AVUKAT", bitis=d(2026, 12, 10))])
    assert len(out) == 2


def test_genel_basliklar_birlesmez():
    # İkisinde de ayırt edici kelime yok → emin olunamaz.
    out = birlestir([_i(KAMUILAN, "k", "SELÇUK ÜNİVERSİTESİ", "2 ALACAK"),
                     _i(KARIYER, "g", "SELÇUK ÜNİVERSİTESİ", "SÖZLEŞMELİ PERSONEL ALIM İLANI")])
    assert len(out) == 2


def test_belirsiz_eslesme_birlesmez():
    # Kamuilan'daki ilan Kariyer'de iki ilana birden uyuyor → hiçbiri birleşmez.
    out = birlestir([_i(KAMUILAN, "k", "X BAKANLIĞI", "5 AVUKAT ALACAK"),
                     _i(KARIYER, "g1", "X BAKANLIĞI", "AVUKAT"),
                     _i(KARIYER, "g2", "X BAKANLIĞI", "AVUKAT ALIMI İLANI")])
    assert len(out) == 3


def test_kurum_kelimeleri_basliktan_dusulur():
    out = birlestir([
        _i(KAMUILAN, "k", "YÜKSEKÖĞRETİM KALİTE KURULU", "5 UZMAN YARDIMCISI ALACAK"),
        _i(KARIYER, "g", "YÜKSEKÖĞRETİM KALİTE KURULU BAŞKANLIĞI",
           "5 Adet Yükseköğretim Kalite Kurulu Uzman Yardımcısı Alımı")])
    assert len(out) == 1


def test_ayni_kaynak_icinde_birlesmez_ve_tur_eklenir():
    out = birlestir([_i(ISKUR, "1", "A", "Temizlik Görevlisi"),
                     _i(ISKUR, "2", "A", "Temizlik Görevlisi")])
    assert len(out) == 2
    assert all(r["tur"] == "isci" for r in out)


def test_kaynaklarda_anahtar_var():
    out = birlestir([_i(ISKUR, "7", "A", "Temizlik Görevlisi")])
    assert out[0]["kaynaklar"][0]["anahtar"] == "iskur:7"


def test_kisitlama_ve_kurum_duyurusu_kayda_islenir():
    out = birlestir([
        _i(KAMUILAN, "k1", "ETİ MADEN İŞLETMELERİ GENEL MÜDÜRLÜĞÜ", "7 ENGELLİ VE 6 ESKİ HÜKÜMLÜ İŞÇİ ALACAK"),
        _i(KAMUILAN, "k2", "BARTIN ÜNİVERSİTESİ", "4 ÖĞRETİM ELEMANI ALACAK"),
        _i(KAMUILAN, "k3", "BARTIN ÜNİVERSİTESİ REKTÖRLÜĞÜ", "ÖĞRETİM ÜYESİ İPTAL İLANI", bitis=d(2026, 12, 18)),
        _i(KAMUILAN, "k4", "UŞAK ÜNİVERSİTESİ", "9 ÖĞRETİM ELEMANI ALACAK"),
    ])
    r = {x["kaynak_id"]: x for x in out}
    assert r["k1"]["kisitlama"] == "kisitli"
    assert r["k3"]["tur"] == "duyuru"
    assert r["k2"]["kurum_duyurusu"] is True   # aynı kurumun iptal duyurusu var
    assert r["k3"]["kurum_duyurusu"] is False  # duyurunun kendisi işaretlenmez
    assert r["k4"]["kurum_duyurusu"] is False
