from datetime import date as d

from toplayici.tarih import tr_aralik, tr_tarih

BUGUN = d(2026, 12, 9)


def test_noktali():
    assert tr_tarih("09.12.2026", BUGUN) == d(2026, 12, 9)


def test_ay_adli_gun_adli():
    assert tr_tarih("09 Aralık 2026 Çarşamba", BUGUN) == d(2026, 12, 9)
    assert tr_tarih("9 ARALIK 2026", BUGUN) == d(2026, 12, 9)


def test_iso():
    assert tr_tarih("2026-12-09T17:00:00", BUGUN) == d(2026, 12, 9)


def test_aralik_ayni_ay():
    assert tr_aralik("9 Aralık - 23 Aralık", BUGUN) == (d(2026, 12, 9), d(2026, 12, 23))


def test_yil_gecisi():
    assert tr_aralik("25 Aralık - 11 Ocak", BUGUN) == (d(2026, 12, 25), d(2027, 1, 11))
    assert tr_aralik("13 Ocak - 20 Ocak", BUGUN) == (d(2027, 1, 13), d(2027, 1, 20))
    assert tr_aralik("25 Kasım - 14 Aralık", BUGUN) == (d(2026, 11, 25), d(2026, 12, 14))


def test_parantezli_aralik():
    assert tr_aralik(" ( 9 Aralık - 23 Aralık) ", BUGUN) == (d(2026, 12, 9), d(2026, 12, 23))


def test_okunamayan():
    assert tr_tarih("belirtilmemiş", BUGUN) is None
    assert tr_tarih("31 Şubat 2027", BUGUN) is None
    assert tr_tarih("", BUGUN) is None
    assert tr_aralik("yakında", BUGUN) == (None, None)


def test_gecmis_ilan_gelecege_atilmaz():
    # 69 gün önce biten ilan 2027'ye kaymamalı (yoksa aktif görünür).
    assert tr_aralik("1 Ekim - 15 Ekim", BUGUN) == (d(2026, 10, 1), d(2026, 10, 15))
    assert tr_tarih("1 Ekim", BUGUN) == d(2026, 10, 1)
