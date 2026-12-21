import pytest
import requests

from toplayici import http


class Oturum:
    def __init__(self, *sonuclar):
        self.sonuclar = list(sonuclar)

    def request(self, *a, **k):
        s = self.sonuclar.pop(0)
        if isinstance(s, Exception):
            raise s
        r = requests.Response()
        r.status_code = s
        return r


@pytest.fixture(autouse=True)
def beklemesiz(monkeypatch):
    monkeypatch.setattr(http.time, "sleep", lambda _: None)


def test_kopan_baglanti_yeniden_denenir():
    assert http.getir(Oturum(requests.ConnectionError(), requests.ConnectionError(), 200), "u").status_code == 200


def test_surekli_kopuyorsa_hata_verir():
    with pytest.raises(requests.ConnectionError):
        http.getir(Oturum(*[requests.ConnectionError()] * len(http.TEKRAR_BEKLEME_SN)), "u")


def test_reddeden_site_zorlanmaz():
    o = Oturum(403, 200)
    with pytest.raises(http.KaynakEngellendi):
        http.getir(o, "u")
    assert o.sonuclar == [200]
