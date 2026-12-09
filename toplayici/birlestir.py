"""Farklı sitelerde yayımlanan aynı ilanı tek kayda indirir — yalnız eminken.

İki ilan birleşir ancak:
  * farklı kaynaklardan,
  * normalleştirilmiş kurum adı aynı,
  * ikisinde de bitiş tarihi var ve aynı,
  * başlıkların ayırt edici kelimeleri (genel kelimeler ve kurum adı atılınca) boş değil
    ve benzerliği >= ESIK,
  * ve eşleşme tek: ilan karşı kaynakta yalnız bir adaya uyuyor (ve o aday da yalnız ona).
"""
from __future__ import annotations

import re
from collections import defaultdict

from toplayici.model import ILANGOV, ISKUR, KAMUILAN, KARIYER, Ilan
from toplayici.tur import kisitlama_bul, tr_buyuk, tur_bul

ESIK = 0.6
ONCELIK = [KARIYER, KAMUILAN, ILANGOV, ISKUR]  # kalıcı linki olan önce

_GENEL = {
    "ALACAK", "ALIM", "ALIMI", "ALIMINA", "ALINACAK", "İLAN", "İLANI", "ADET", "GİRİŞ",
    "SINAV", "SINAVI", "SINAVINA", "DUYURU", "DUYURUSU", "PERSONEL", "PERSONELİ",
    "SÖZLEŞMELİ", "DESTEK", "VE", "İLE", "İÇİN", "ÜZERE", "YILI", "İLİŞKİN",
}
_KURUM_SONEK = {"REKTÖRLÜĞÜ", "BAŞKANLIĞI", "MÜDÜRLÜĞÜ", "GENEL"}
_KELIME = re.compile(r"[A-ZÇĞİÖŞÜ]+")


def _kelimeler(s: str) -> list[str]:
    return _KELIME.findall(tr_buyuk(s))


def kurum_normal(kurum: str) -> str:
    k = _kelimeler(kurum)
    if k[:2] == ["TÜRKİYE", "CUMHURİYETİ"]:
        k = k[2:]
    elif k[:1] in (["T"], ["TC"]):
        k = k[2:] if k[:2] == ["T", "C"] else k[1:]
    while k and k[-1] in _KURUM_SONEK:
        k = k[:-1]
    return " ".join(k)


def _ayirt_edici(ilan: Ilan) -> frozenset[str]:
    dus = _GENEL | set(_kelimeler(ilan.kurum))
    return frozenset(w for w in _kelimeler(ilan.baslik) if len(w) > 1 and w not in dus)


def _benzer(a: frozenset, b: frozenset) -> bool:
    return bool(a) and bool(b) and len(a & b) / len(a | b) >= ESIK


def _oncelik(i: Ilan) -> int:
    return ONCELIK.index(i.kaynak) if i.kaynak in ONCELIK else len(ONCELIK)


def _kayit(grup: list[Ilan]) -> dict:
    grup = sorted(grup, key=_oncelik)
    ana = grup[0]
    d = ana.to_dict()
    for diger in grup[1:]:
        for alan, deger in diger.to_dict().items():
            if d.get(alan) in (None, "") and deger not in (None, ""):
                d[alan] = deger
    d["id"] = ana.anahtar
    turler = [tur_bul(i) for i in grup]
    d["tur"] = ("duyuru" if "duyuru" in turler
                else next((t for t in turler if t != "diger"), "diger"))
    d["kisitlama"] = next((k for k in map(kisitlama_bul, grup) if k), "")
    d["kaynaklar"] = [{"kaynak": i.kaynak, "anahtar": i.anahtar, "link": i.link,
                       "link_kalici": i.link_kalici}
                      for i in grup]
    return d


def birlestir(ilanlar: list[Ilan]) -> list[dict]:
    kova: dict[tuple, list[int]] = defaultdict(list)
    for n, i in enumerate(ilanlar):
        if i.bitis:
            kova[(kurum_normal(i.kurum), i.bitis)].append(n)
    kelime = [_ayirt_edici(i) for i in ilanlar]

    # aday[n][kaynak] = n'nin o kaynaktaki benzer ilanları
    aday: dict[int, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    for uyeler in kova.values():
        for x in uyeler:
            for y in uyeler:
                if ilanlar[x].kaynak != ilanlar[y].kaynak and _benzer(kelime[x], kelime[y]):
                    aday[x][ilanlar[y].kaynak].append(y)

    ebeveyn = list(range(len(ilanlar)))

    def kok(n: int) -> int:
        while ebeveyn[n] != n:
            ebeveyn[n] = ebeveyn[ebeveyn[n]]
            n = ebeveyn[n]
        return n

    for x, kaynaklar in aday.items():
        for kaynak, ys in kaynaklar.items():
            if len(ys) != 1:
                continue
            y = ys[0]
            if aday[y][ilanlar[x].kaynak] == [x]:
                ebeveyn[kok(x)] = kok(y)

    gruplar: dict[int, list[Ilan]] = defaultdict(list)
    for n, i in enumerate(ilanlar):
        gruplar[kok(n)].append(i)
    kayitlar = [(_kayit(g), {kurum_normal(i.kurum) for i in g}) for g in gruplar.values()]
    # Kurumun iptal/düzeltme duyurusu varsa diğer ilanlarına uyarı düşülür.
    duyurulu = set().union(*(k for r, k in kayitlar if r["tur"] == "duyuru"))
    for r, k in kayitlar:
        r["kurum_duyurusu"] = r["tur"] != "duyuru" and bool(k & duyurulu)
    return [r for r, _ in kayitlar]
