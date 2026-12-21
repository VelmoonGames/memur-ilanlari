from datetime import date, datetime, timedelta, timezone

from toplayici.calistir import calistir
from toplayici.model import ISKUR, KAMUILAN, KARIYER, Ilan

TZ = timezone(timedelta(hours=3))
BUGUN = date(2026, 12, 9)
SIMDI = datetime(2026, 12, 9, 14, 0, tzinfo=TZ)
SONRA = SIMDI + timedelta(hours=1)


def _i(kaynak, kid, baslik="Avukat", bitis=date(2026, 12, 20)):
    return Ilan(kaynak=kaynak, kaynak_id=kid, kurum=f"KURUM {kid}", baslik=baslik,
                link=f"https://{kaynak}/{kid}", bitis=bitis)


def _hata():
    raise RuntimeError("site kapalı")


def test_ilk_calisma():
    v = calistir(BUGUN, SIMDI, {KARIYER: lambda: [_i(KARIYER, "a")],
                                ISKUR: lambda: [_i(ISKUR, "b", "Temizlik")]}, None)
    assert v["guncelleme"] == SIMDI.isoformat()
    assert len(v["ilanlar"]) == 2
    assert v["kaynak_durum"][KARIYER] == {"ok": True, "son_basari": SIMDI.isoformat(),
                                          "adet": 1, "hata": None}
    # İlk çalışmada her şey "yeni" sayılmaz.
    assert all(i["ilk_gorulme"] is None for i in v["ilanlar"])


def test_istisna_digerlerini_durdurmaz_ve_eski_veri_korunur():
    v1 = calistir(BUGUN, SIMDI, {KARIYER: lambda: [_i(KARIYER, "a")],
                                 KAMUILAN: lambda: [_i(KAMUILAN, "k")]}, None)
    v2 = calistir(BUGUN, SONRA, {KARIYER: _hata,
                                 KAMUILAN: lambda: [_i(KAMUILAN, "k"), _i(KAMUILAN, "k2")]}, v1)
    d = v2["kaynak_durum"][KARIYER]
    assert d["ok"] is False and "site kapalı" in d["hata"]
    assert d["son_basari"] == SIMDI.isoformat()  # son başarılı saat değişmez
    assert v2["kaynak_durum"][KAMUILAN]["ok"] is True
    ids = {i["id"] for i in v2["ilanlar"]}
    assert ids == {"kariyerkapisi:a", "kamuilan:k", "kamuilan:k2"}


def test_bos_sonuc_hata_sayilir():
    v1 = calistir(BUGUN, SIMDI, {KARIYER: lambda: [_i(KARIYER, "a")]}, None)
    v2 = calistir(BUGUN, SONRA, {KARIYER: lambda: []}, v1)
    assert v2["kaynak_durum"][KARIYER]["ok"] is False
    assert "hiç ilan" in v2["kaynak_durum"][KARIYER]["hata"]
    assert [i["id"] for i in v2["ilanlar"]] == ["kariyerkapisi:a"]


def test_hic_basari_yoksa_son_basari_bos():
    v = calistir(BUGUN, SIMDI, {KARIYER: _hata}, None)
    assert v["kaynak_durum"][KARIYER]["son_basari"] is None
    assert v["ilanlar"] == []


def test_ilk_gorulme_korunur_yeni_ilan_simdi_alir():
    v1 = calistir(BUGUN, SIMDI, {KARIYER: lambda: [_i(KARIYER, "a")]}, None)
    v2 = calistir(BUGUN, SONRA, {KARIYER: lambda: [_i(KARIYER, "a"), _i(KARIYER, "b", "Şoför")]}, v1)
    g = {i["id"]: i["ilk_gorulme"] for i in v2["ilanlar"]}
    assert g["kariyerkapisi:a"] is None  # ilk çalışmadan beri var
    assert g["kariyerkapisi:b"] == SONRA.isoformat()
    v3 = calistir(BUGUN, SONRA + timedelta(hours=1),
                  {KARIYER: lambda: [_i(KARIYER, "a"), _i(KARIYER, "b", "Şoför")]}, v2)
    assert {i["id"]: i["ilk_gorulme"] for i in v3["ilanlar"]}["kariyerkapisi:b"] == SONRA.isoformat()


def test_eski_ilan_atilir_bugun_biten_kalir():
    v = calistir(BUGUN, SIMDI, {KARIYER: lambda: [
        _i(KARIYER, "eski", bitis=BUGUN - timedelta(days=31)),
        _i(KARIYER, "yakin", "Şoför", bitis=BUGUN - timedelta(days=3)),
        _i(KARIYER, "bugun", "Tekniker", bitis=BUGUN),
        _i(KARIYER, "tarihsiz", "Hizmetli", bitis=None)]}, None)
    assert {i["id"] for i in v["ilanlar"]} == {
        "kariyerkapisi:yakin", "kariyerkapisi:bugun", "kariyerkapisi:tarihsiz"}


def _n(kaynak, n):
    return [_i(kaynak, f"x{k}", f"Unvan{k}") for k in range(n)]


def test_ani_dusus_eski_veri_korunur():
    v1 = calistir(BUGUN, SIMDI, {KAMUILAN: lambda: _n(KAMUILAN, 20)}, None)
    v2 = calistir(BUGUN, SONRA, {KAMUILAN: lambda: _n(KAMUILAN, 5)}, v1)
    d = v2["kaynak_durum"][KAMUILAN]
    assert d["ok"] is False and "düşüş" in d["hata"]
    assert d["son_basari"] == SIMDI.isoformat()
    assert len(v2["ilanlar"]) == 20


def test_ani_dusus_uc_saat_surerse_kabul_edilir():
    v = calistir(BUGUN, SIMDI, {KAMUILAN: lambda: _n(KAMUILAN, 20)}, None)
    for saat in range(1, 3):
        v = calistir(BUGUN, SIMDI + timedelta(hours=saat), {KAMUILAN: lambda: _n(KAMUILAN, 5)}, v)
        assert v["kaynak_durum"][KAMUILAN]["ok"] is False
    v = calistir(BUGUN, SIMDI + timedelta(hours=3), {KAMUILAN: lambda: _n(KAMUILAN, 5)}, v)
    assert v["kaynak_durum"][KAMUILAN]["ok"] is True
    assert len(v["ilanlar"]) == 5


def test_normal_azalma_kabul():
    v1 = calistir(BUGUN, SIMDI, {KAMUILAN: lambda: _n(KAMUILAN, 20)}, None)
    v2 = calistir(BUGUN, SONRA, {KAMUILAN: lambda: _n(KAMUILAN, 12)}, v1)
    assert v2["kaynak_durum"][KAMUILAN]["ok"] is True
    assert len(v2["ilanlar"]) == 12


def test_sartlar_kayda_eklenir_ve_ayrinti_hatasi_listeyi_bozmaz():
    from datetime import date, datetime, timezone

    from toplayici.calistir import calistir
    from toplayici.model import Ilan
    i = Ilan(kaynak="iskur", kaynak_id="1", kurum="K", baslik="B", link="https://x", bitis=date(2026, 12, 25))
    metin = "yasal işlem yapma hakları saklıdır Öğrenim ve Kişisel Bilgiler MAKİNE Lisans × İlan Geri"
    simdi = datetime(2026, 12, 21, tzinfo=timezone.utc)
    v = calistir(simdi.date(), simdi, {"iskur": lambda: [i]}, None, lambda ham: {"iskur:1": metin})
    assert v["ilanlar"][0]["sartlar"]["ogrenim"] == ["lisans"]

    def patla(ham):
        raise RuntimeError
    v = calistir(simdi.date(), simdi, {"iskur": lambda: [i]}, None, patla)
    assert len(v["ilanlar"]) == 1 and v["ilanlar"][0]["sartlar"] is None
