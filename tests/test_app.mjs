import { test } from "node:test";
import assert from "node:assert/strict";
import { katla, filtrele, varsayilanFiltre, yeniMi, kalanGun, saatMetni, guvenliLink } from "../docs/app.js";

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
