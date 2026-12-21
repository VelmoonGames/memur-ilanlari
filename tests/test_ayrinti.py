import json
from datetime import datetime, timedelta, timezone

from toplayici import ayrinti
from toplayici.http import KaynakEngellendi

SIMDI = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
HAM = {"iskur": [{"kaynak_id": str(n), "link": "x"} for n in range(8)]}


def _calis(tmp_path, oku, ham=HAM, simdi=SIMDI):
    return ayrinti.metinler(ham, simdi, tmp_path / "a.json", {"iskur": lambda kayitlar: oku})


def test_her_ilan_bir_kez_okunur(tmp_path):
    okunan = []
    oku = lambda k: okunan.append(k["kaynak_id"]) or f"metin {k['kaynak_id']}"
    assert _calis(tmp_path, oku)["iskur:3"] == "metin 3"
    _calis(tmp_path, oku, simdi=SIMDI + timedelta(hours=1))
    assert len(okunan) == 8
    _calis(tmp_path, oku, simdi=SIMDI + timedelta(hours=60))  # eskiyen yeniden okunur
    assert len(okunan) == 16


def test_hatali_ilan_sonra_yeniden_denenir(tmp_path):
    def bozuk(k):
        if k["kaynak_id"] == "3":
            raise ValueError("bozuk")
        return "iyi"
    m = _calis(tmp_path, bozuk)
    assert "iskur:3" not in m and len(m) == 7
    assert _calis(tmp_path, lambda k: "iyi")["iskur:3"] == "iyi"


def test_engellenince_ve_art_arda_hatada_durur(tmp_path):
    n = []

    def engel(k):
        n.append(1)
        raise KaynakEngellendi("403")
    assert _calis(tmp_path, engel) == {} and len(n) == 1
    n.clear()

    def hata(k):
        n.append(1)
        raise ValueError
    assert _calis(tmp_path, hata) == {} and len(n) == ayrinti.ARDISIK_HATA_SINIRI


def test_kalkan_ilan_onbellekten_silinir(tmp_path):
    _calis(tmp_path, lambda k: "m")
    _calis(tmp_path, lambda k: "m", ham={"iskur": HAM["iskur"][:2]})
    assert set(json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))) == {"iskur:0", "iskur:1"}
