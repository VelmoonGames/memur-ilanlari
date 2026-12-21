import { test } from "node:test";
import assert from "node:assert/strict";
import { katla, filtrele, varsayilanFiltre, yeniMi, kalanGun, saatMetni, guvenliLink, turkiyeZamani, butonYazisi, grupla, sartUygun, puanOku, sartYazilari } from "../docs/app.js";

const I = (o) => ({ id: o.id || "x", kurum: "K", baslik: "B", sehir: null, bitis: "2026-12-20",
  tarih_ham: "", kategori_ham: "", tur: "memur", kisitlama: "", ilk_gorulme: null,
  kaynaklar: [{ kaynak: "kariyerkapisi", link: "https://kariyerkapisi.gov.tr/x", link_kalici: true }], ...o });
const F = (o = {}) => ({ ...varsayilanFiltre(), bugun: "2026-12-09", ...o });
const ids = (l) => l.map((x) => x.id).sort();

test("test_turkce_arama", () => {
  const l = [I({ id: "a", sehir: "İZMİR" }), I({ id: "b", kurum: "ISPARTA BELEDİYESİ" }),
             I({ id: "c", baslik: "SÖZLEŞMELİ DESTEK PERSONELİ (ŞOFÖR)" })];
  assert.deepEqual(ids(filtrele(l, F({ q: "izmir" }))), ["a"]);
  assert.deepEqual(ids(filtrele(l, F({ q: "isparta" }))), ["b"]);
  assert.deepEqual(ids(filtrele(l, F({ q: "Isparta" }))), ["b"]);
  assert.deepEqual(ids(filtrele(l, F({ q: "sofor" }))), ["c"]);
  assert.deepEqual(ids(filtrele(l, F({ q: "  şoför  destek " }))), ["c"]);
  assert.equal(katla("İSTANBUL"), katla("istanbul"));
});

test("test_bugun_biten_gorunur", () => {
  assert.deepEqual(ids(filtrele([I({ id: "a", bitis: "2026-12-09" })], F())), ["a"]);
});

test("test_suresi_gecen_gizli_tarihsiz_gorunur", () => {
  const l = [I({ id: "a", bitis: "2026-12-08" }), I({ id: "b", bitis: null })];
  assert.deepEqual(ids(filtrele(l, F())), ["b"]);
});

test("test_akademik_varsayilan_gizli", () => {
  const l = [I({ id: "a", tur: "akademik" }), I({ id: "b", tur: "isci" })];
  assert.deepEqual(ids(filtrele(l, F())), ["b"]);
  assert.deepEqual(ids(filtrele(l, F({ turler: new Set(["akademik", "isci"]) }))), ["a", "b"]);
});

test("kisitli_ilanlar_varsayilan_gizli", () => {
  const l = [I({ id: "a", kisitlama: "engelli" }), I({ id: "b" })];
  assert.deepEqual(ids(filtrele(l, F())), ["b"]);
  assert.deepEqual(ids(filtrele(l, F({ kisitli: true }))), ["a", "b"]);
});

test("sehir_filtresi_sehir_alanina_veya_kurum_adina_bakar", () => {
  const l = [I({ id: "a", sehir: "ANKARA" }), I({ id: "b", kurum: "ANKARA ÜNİVERSİTESİ" }),
             I({ id: "c", kurum: "İÇİŞLERİ BAKANLIĞI" })];
  assert.deepEqual(ids(filtrele(l, F({ sehir: "ANKARA" }))), ["a", "b"]);
});

test("kaynak_filtresi", () => {
  const l = [I({ id: "a" }), I({ id: "b", kaynaklar: [{ kaynak: "iskur", link: "https://esube.iskur.gov.tr/x" }] })];
  assert.deepEqual(ids(filtrele(l, F({ kaynak: "iskur" }))), ["b"]);
});

test("siralama_bitise_gore_tarihsizler_sonda", () => {
  const l = [I({ id: "c", bitis: null }), I({ id: "b", bitis: "2026-12-20" }), I({ id: "a", bitis: "2026-12-10" })];
  assert.deepEqual(filtrele(l, F()).map((x) => x.id), ["a", "b", "c"]);
});

test("yeniMi", () => {
  const simdi = Date.parse("2026-12-09T14:00:00+03:00");
  assert.equal(yeniMi(I({ ilk_gorulme: "2026-12-09T10:00:00+03:00" }), simdi), true);
  assert.equal(yeniMi(I({ ilk_gorulme: "2026-12-08T10:00:00+03:00" }), simdi), false);
  assert.equal(yeniMi(I({ ilk_gorulme: null }), simdi), false);
});

test("kalanGun", () => {
  assert.equal(kalanGun(I({ bitis: "2026-12-23" }), "2026-12-09"), 14);
  assert.equal(kalanGun(I({ bitis: "2026-12-09" }), "2026-12-09"), 0);
  assert.equal(kalanGun(I({ bitis: null }), "2026-12-09"), null);
});

test("saatMetni", () => {
  assert.equal(saatMetni("2026-12-09T17:00:00"), "17:00");
  assert.equal(saatMetni("2026-12-14T23:59:00"), null);
  assert.equal(saatMetni("9 Aralık - 23 Aralık"), null);
});

test("guvenliLink", () => {
  assert.equal(guvenliLink("https://kariyerkapisi.gov.tr/IlanDetay?i=1"), "https://kariyerkapisi.gov.tr/IlanDetay?i=1");
  assert.equal(guvenliLink("javascript:alert(1)"), null);
  assert.equal(guvenliLink("ftp://x"), null);
});

test("sehir_alani_varsa_kurum_adina_bakilmaz", () => {
  // Kurum Ankara'da ama iş yeri/başvuru Düzce: Ankara filtresinde çıkmamalı.
  const l = [I({ id: "a", kurum: "DSİ 5.BÖLGE MÜDÜRLÜĞÜ ANKARA", sehir: "DÜZCE" })];
  assert.deepEqual(ids(filtrele(l, F({ sehir: "ANKARA" }))), []);
  assert.deepEqual(ids(filtrele(l, F({ sehir: "DÜZCE" }))), ["a"]);
});

test("duyurular_varsayilan_gizli", () => {
  const l = [I({ id: "a", tur: "duyuru" }), I({ id: "b" })];
  assert.deepEqual(ids(filtrele(l, F())), ["b"]);
  assert.deepEqual(ids(filtrele(l, F({ turler: new Set(["memur", "duyuru"]) }))), ["a", "b"]);
});

test("kapanis_saati_gecen_bugunku_ilan_gizli", () => {
  const l = [I({ id: "a", bitis: "2026-12-09", tarih_ham: "2026-12-09T16:00:00" }),
             I({ id: "b", bitis: "2026-12-09", tarih_ham: "9 Aralık - 9 Aralık" })];
  assert.deepEqual(ids(filtrele(l, F({ saat: "15:59" }))), ["a", "b"]);
  assert.deepEqual(ids(filtrele(l, F({ saat: "16:00" }))), ["b"]);
});

test("bugun_ve_saat_turkiye_saatine_gore", () => {
  // Almanya'da 23:30 iken Türkiye'de ertesi gün 01:30.
  assert.deepEqual(turkiyeZamani(new Date("2026-12-09T22:30:00Z")), { bugun: "2026-12-10", saat: "01:30" });
  assert.deepEqual(turkiyeZamani(new Date("2026-12-09T08:05:00Z")), { bugun: "2026-12-09", saat: "11:05" });
});

test("sehir_kurum_adinda_tam_kelime_olarak_aranir", () => {
  const l = [I({ id: "a", kurum: "KARŞIYAKA BELEDİYESİ" }), I({ id: "b", kurum: "KARS İL ÖZEL İDARESİ" }),
             I({ id: "c", kurum: "HATAY MUSTAFA KEMAL ÜNİVERSİTESİ" }), I({ id: "d", kurum: "MUŞ ALPARSLAN ÜNİVERSİTESİ" })];
  assert.deepEqual(ids(filtrele(l, F({ sehir: "KARS" }))), ["b"]);
  assert.deepEqual(ids(filtrele(l, F({ sehir: "MUŞ" }))), ["d"]);
});

test("buton_yazisi_linkin_gittigi_siteyi_soyler", () => {
  assert.equal(butonYazisi({ kaynak: "kariyerkapisi", link: "https://kariyerkapisi.gov.tr/IlanDetay?i=1" }), "Kariyer Kapısı'nda aç");
  assert.equal(butonYazisi({ kaynak: "kariyerkapisi", link: "https://www.turkiye.gov.tr/x" }), "Başvuru sayfasını aç (turkiye.gov.tr)");
  assert.equal(butonYazisi({ kaynak: "kamuilan", link: "https://kamuilan.sbb.gov.tr/" }), "kamuilan'da bul");
  assert.equal(butonYazisi({ kaynak: "iskur", link: "https://esube.iskur.gov.tr/x" }), "İŞKUR'da aç");
});

test("test_grupla_kalan_sureye_gore", () => {
  const g = grupla([
    I({ id: "bugun", bitis: "2026-12-09" }), I({ id: "iki", bitis: "2026-12-11" }),
    I({ id: "uc", bitis: "2026-12-12" }), I({ id: "yedi", bitis: "2026-12-16" }),
    I({ id: "sekiz", bitis: "2026-12-17" }), I({ id: "yok", bitis: null }),
    I({ id: "iptal", bitis: "2026-12-09", tur: "duyuru" }),
  ], "2026-12-09");
  assert.deepEqual(g.map((x) => [x.ad, x.ilanlar.map((i) => i.id)]), [
    ["Bugün son gün", ["bugun"]],
    ["2 gün içinde bitiyor", ["iki"]],
    ["7 gün içinde bitiyor", ["uc", "yedi"]],
    ["Daha sonra bitiyor", ["sekiz"]],
    ["Son tarihi okunamayanlar", ["yok"]],
    ["İptal ve düzeltme duyuruları", ["iptal"]],
  ]);
});

test("test_grupla_bos_grup_gostermez", () => {
  assert.deepEqual(grupla([], "2026-12-09"), []);
});

const S = (sartlar) => I({ sartlar });
const uy = (sartlar, o) => sartUygun(S(sartlar), F(o));

test("test_okunamayan_sart_ilani_gizlemez", () => {
  const hepsi = { ogrenim: "lisans", kpss: 10, kpssYok: true, belge: "ehliyet" };
  assert.ok(uy(undefined, hepsi));
  assert.ok(uy({ ogrenim: null, kpss: null, belgeler: null }, hepsi));
  assert.equal(filtrele([S(undefined)], F(hepsi)).length, 1);
});

test("test_ogrenim_filtresi", () => {
  const s = { ogrenim: ["onlisans", "lisans"], kpss: null, belgeler: [] };
  assert.ok(uy(s, { ogrenim: "lisans" }));
  assert.ok(uy(s, { ogrenim: "onlisans" }));
  assert.ok(!uy(s, { ogrenim: "ortaogretim" }));
});

test("test_kpss_filtresi", () => {
  const p = (min, max) => ({ ogrenim: null, belgeler: [], kpss: { durum: "puan", min, max } });
  assert.ok(uy(p(60, 60), { kpss: 60 }));
  assert.ok(!uy(p(70, 70), { kpss: 69.9 }));
  assert.ok(uy(p(60, 80), { kpss: 65 })); // en düşük taban esas
  const d = (durum) => ({ ogrenim: null, belgeler: [], kpss: { durum } });
  assert.ok(uy(d("var"), { kpss: 10 }));
  assert.ok(uy(d("yok"), { kpss: 10 }));
  assert.ok(uy(d("yok"), { kpssYok: true }));
  assert.ok(!uy(d("var"), { kpssYok: true }));
  assert.ok(uy(d("istege"), { kpssYok: true })); // KPSS puanı olmayan da başvurabiliyor
  assert.ok(!uy(p(60, 60), { kpssYok: true }));
});

test("test_belge_filtresi", () => {
  assert.ok(uy({ belgeler: ["ehliyet"] }, { belge: "ehliyet" }));
  assert.ok(!uy({ belgeler: [] }, { belge: "ehliyet" }));
});

test("test_puan_oku", () => {
  assert.equal(puanOku("72,5"), 72.5);
  assert.equal(puanOku(" 60 "), 60);
  for (const x of ["", null, "abc", "101", "-5", "7 2"]) assert.equal(puanOku(x), null);
});

test("test_sart_yazilari", () => {
  assert.deepEqual(sartYazilari(I({})).map((x) => x.yazi), ["Şartları okunamadı, ilana bakın"]);
  assert.deepEqual(sartYazilari(S({ ogrenim: ["lisans", "onlisans"], ogrenim_kesin: true, kpss: { durum: "puan", min: 60, max: 70 }, belgeler: ["ehliyet"] })).map((x) => x.yazi),
    ["Öğrenim: Önlisans, Lisans", "KPSS: en az 60–70, kadroya göre", "İlanda geçen belge: Ehliyet / SRC"]);
  assert.ok(sartYazilari(S({ ogrenim: null, kpss: { durum: "yok" }, belgeler: [] }))[0].eksik);
});
