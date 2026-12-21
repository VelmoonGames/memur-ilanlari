import { bilgiDegistir, cozumle, ilanBilgisi, ilanBul, ilanDegistir, ilanlariAyir, kadroBul, kadroDegistir, kadroTasi, kodMetni, tercihBilgisi } from "../docs/kayit.js";
import { benzerBolumler, bolumBul, kadroFiltrele, osymEskidi, tabanKur, tercihHali, varsayilanTercih } from "../docs/tercih.js";
import { test } from "node:test";
import assert from "node:assert/strict";
import { katla, filtrele, varsayilanFiltre, yeniMi, kalanGun, saatMetni, guvenliLink, turkiyeZamani, butonYazisi, grupla, sartUygun, puanOku, sartYazilari, osymLinki } from "../docs/app.js";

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

// ---- KPSS tercih kadroları
const TV = {
  kodlar: { 2001: "x", 3001: "x", 3173: "x", 4001: "x", 4431: "x", 4531: "x", 1101: "Cinsiyeti erkek olmak.",
    1103: "Cinsiyeti kadın olmak.", 6506: "B Sınıfı Sürücü Belgesi sahibi olmak.", 7335: "Bakınız" },
  bolumler: { ortaogretim: {}, onlisans: { "MUHASEBE": ["3173"] },
    lisans: { "İŞLETME": ["4431"], "TURİZM İŞLETMECİLİĞİ": [], "AKTÜARYA / AKTÜERYA": ["4531"] } },
  kadrolar: [
    ["1", "lisans", "VAN", ["4431", "4531"]], ["2", "lisans", "ANKARA", ["4001", "1101"]],
    ["3", "lisans", "ANKARA", ["4531", "6506"]], ["4", "onlisans", "IĞDIR", ["3173", "1103"]],
    ["5", "lisans", "İZMİR", ["7335"]], ["6", "ortaogretim", "BURSA", ["2001"]],
  ].map(([kod, duzey, il, nitelik]) => ({ kod, duzey, il, nitelik, unvan: "MEMUR", kurum: "K", ilce: "", birim: "", istihdam: "MEMUR", adet: 1 })),
};
const kodlari = (ek) => kadroFiltrele(TV, { ...varsayilanTercih(), ...ek }).map((k) => k.kod).sort().join("");

test("kadro: düzey, il ve arama", () => {
  assert.equal(kodlari({}), "123456");
  assert.equal(kodlari({ duzey: "onlisans" }), "4");
  assert.equal(kodlari({ il: "ANKARA" }), "23");
  assert.equal(kodlari({ q: "igdir memur" }), "4");
});

test("kadro: bölüm ÖSYM eşlemesiyle; her bölüme açık ve öğrenim kodu olmayan kalır", () => {
  assert.equal(kodlari({ duzey: "lisans", bolum: "işletme" }), "125");
  assert.equal(kodlari({ duzey: "lisans", bolum: "aktüerya" }), "1235");
  assert.equal(kodlari({ duzey: "lisans", bolum: "olmayan bölüm" }), "1235"); // eşleşme yok: filtre yok
  assert.equal(kodlari({ duzey: "", bolum: "işletme" }), "123456"); // düzeysiz bölüm uygulanmaz
});

test("kadro: tam bölüm adı benzerlerini getirmez", () => {
  assert.deepEqual(bolumBul(TV.bolumler.lisans, "İşletme"), ["İŞLETME"]);
  assert.deepEqual(benzerBolumler(TV.bolumler.lisans, "işletme", ["İŞLETME"]), ["TURİZM İŞLETMECİLİĞİ"]);
  assert.deepEqual(bolumBul(TV.bolumler.lisans, "işlet"), ["İŞLETME", "TURİZM İŞLETMECİLİĞİ"]);
});

test("kadro: cinsiyet, belge, her bölüme açık", () => {
  assert.equal(kodlari({ cinsiyet: "kadin" }), "13456");
  assert.equal(kodlari({ cinsiyet: "erkek" }), "12356");
  assert.equal(kodlari({ belge: "surucu" }), "3");
  assert.equal(kodlari({ herBolum: true }), "26");
});

test("tercih hali: başlamadan, açıkken, bitince", () => {
  const o = { acik: true, baslangic: "2026-12-17T14:45", bitis: "2026-12-24T23:59" };
  assert.equal(tercihHali(o, "2026-12-17T14:44"), "bekliyor");
  assert.equal(tercihHali(o, "2026-12-24T23:59"), "acik");
  assert.equal(tercihHali(o, "2026-12-25T00:00"), "bitti");
  assert.equal(tercihHali({ acik: false }, "2026-12-21T10:00"), "yok");
  assert.equal(tercihHali(undefined, "2026-12-21T10:00"), "yok");
});

test("ÖSYM linki yalnız osym.gov.tr", () => {
  assert.ok(osymLinki("https://ais.osym.gov.tr") && osymLinki("https://osym.gov.tr/"));
  assert.ok(!osymLinki("https://sahteosym.gov.tr/") && !osymLinki("yok"));
});

// ---------------------------------------------------------------- kaydetme ve hatırlama

const KI = (kod, o = {}) => I({ id: kod, bitis: "2026-12-24", kaynaklar: [{ kaynak: "iskur", anahtar: kod, link: "https://esube.iskur.gov.tr/" }], ...o });

test("kayıt: bozuk veri boş listeye döner", () => {
  for (const m of [null, "", "{", "5", '{"ilan":5,"kadro":[null,{"kod":"1"}],"bilgi":{"ogrenim":{}}}']) {
    assert.deepEqual(cozumle(m), { ilan: [], kadro: [], bilgi: {} });
  }
});

test("kayıt: ilan eklenir, ikinci basışta çıkar; ikinci sitede de çıkınca tanınır", () => {
  const bos = cozumle(null), a = KI("iskur:1");
  const k = ilanDegistir(bos, a);
  assert.ok(ilanBul(k, a));
  const birlesik = { ...a, kaynaklar: [{ kaynak: "kariyerkapisi", anahtar: "kariyerkapisi:9" }, ...a.kaynaklar] };
  assert.ok(ilanBul(k, birlesik));
  assert.equal(ilanBul(k, KI("iskur:2")), undefined);
  assert.deepEqual(ilanDegistir(k, birlesik).ilan, []);
});

test("kayıt: açık olanlar son güne göre, süresi biten ve listeden kalkan ayrı", () => {
  const l = [KI("a", { bitis: "2026-12-30" }), KI("b"), KI("c", { bitis: "2026-12-08" }), KI("d"), KI("e", { bitis: null }),
    KI("s", { bitis: "2026-12-09", tarih_ham: "2026-12-09T17:00:00" })];
  let k = cozumle(null);
  for (const i of l) k = ilanDegistir(k, i);
  const { acik, biten } = ilanlariAyir(k, l.filter((i) => i.id !== "d"), "2026-12-09", "18:00");
  assert.deepEqual(acik.map((i) => i.id), ["b", "a", "e"]);
  assert.deepEqual(biten.map((x) => [x.kayit.anahtarlar[0], x.sure]), [["c", true], ["d", false], ["s", true]]);
});

test("kayıt: tercih sırası yalnız aynı dönemde değişir, uçlarda durur", () => {
  let k = cozumle(null);
  for (const [d, kod] of [["1", "a"], ["0", "x"], ["1", "b"], ["1", "c"]]) k = kadroDegistir(k, d, { kod, unvan: "U", kurum: "K", il: "İ" });
  const sira = (z) => z.kadro.map((x) => x.kod).join("");
  assert.equal(sira(kadroTasi(k, "1", "b", -1)), "bxac");
  assert.equal(sira(kadroTasi(k, "1", "b", 1)), "axcb");
  assert.equal(sira(kadroTasi(k, "1", "a", -1)), "axbc");
  assert.equal(sira(kadroTasi(k, "1", "c", 1)), "axbc");
  assert.ok(kadroBul(k, "1", "a"));
  assert.equal(kadroBul(k, "0", "a"), undefined);
  assert.equal(kodMetni(k.kadro.slice(0, 2)), "1. a - U, K, İ\n2. x - U, K, İ");
});

test("hatırlama: yalnız değişen alan; düzey değişince bölüm unutulur", () => {
  let b = bilgiDegistir({}, "ogrenim", "onlisans");
  b = bilgiDegistir(b, "bolum", "MUHASEBE");
  b = bilgiDegistir(b, "kpss", 62.5);
  b = bilgiDegistir(b, "sehir", "ANKARA");
  assert.deepEqual(ilanBilgisi(b), { ogrenim: "onlisans", sehir: "ANKARA", kpss: 62.5 });
  assert.deepEqual(tercihBilgisi(b), { duzey: "onlisans", bolum: "MUHASEBE", il: "ANKARA", cinsiyet: "" });
  assert.equal(tercihBilgisi(bilgiDegistir(b, "ogrenim", "onlisans")).bolum, "MUHASEBE");
  const c = bilgiDegistir(b, "ogrenim", "lisansustu");
  assert.deepEqual(tercihBilgisi(c), { duzey: "", bolum: "", il: "ANKARA", cinsiyet: "" });
  assert.equal(ilanBilgisi(bilgiDegistir(b, "kpss", null)).kpss, null);
  assert.deepEqual(ilanBilgisi({}), { ogrenim: "", sehir: "", kpss: null });
});

test("taban: yalnız aynı düzey, unvan, öğrenim ve cinsiyet; yakından uzağa; değişen kod sayılmaz", () => {
  const taban = { donemler: [{ ad: "D1", sinav: "2024 KPSS" }, { ad: "D0", sinav: "2024 KPSS" }],
    kodlar: [{ 3001: "Herhangi  bir", 3200: "Muhasebe" }, { 3001: "HERHANGİ BİR", 3200: "Eski metin" }],
    satirlar: [
      [0, "onlisans", "MEMUR", "3001", "", "BAŞKA", "ANKARA", 80], [1, "onlisans", "MEMUR", "3001", "", "KURUM", "İZMİR", 85],
      [1, "onlisans", "MEMUR", "3001", "", "KURUM", "ANKARA", 70.5], [0, "onlisans", "MEMUR", "3001", "1101", "KURUM", "ANKARA", 60],
      [0, "onlisans", "TEKNİKER", "3001", "", "KURUM", "ANKARA", 61], [1, "onlisans", "MEMUR", "3200", "", "KURUM", "ANKARA", 62],
      [0, "onlisans", "MEMUR", "3200", "", "UZAK", "VAN", 63]] };
  const bul = tabanKur(taban, { 3001: "Herhangi bir", 3200: "Muhasebe", 6225: "x" });
  const K = (nitelik) => ({ duzey: "onlisans", unvan: "MEMUR", kurum: "KURUM", il: "ANKARA", nitelik });
  assert.deepEqual(bul(K(["3001", "6225"])).map((x) => x.puan), [70.5, 85, 80]);
  assert.deepEqual(bul(K(["3001", "1101"])).map((x) => x.puan), [60]);
  assert.deepEqual(bul(K(["3200"])).map((x) => x.puan), [63]);
  assert.deepEqual(bul(K(["3001", "3200"])), []);
});

test("ÖSYM uyarısı yalnız 3 saattir okunamıyorsa", () => {
  const s = Date.parse("2026-12-21T20:00:00+03:00");
  assert.equal(osymEskidi({ ok: false, son_basari: "2026-12-21T18:00:00+03:00" }, s), false);
  assert.equal(osymEskidi({ ok: false, son_basari: "2026-12-21T16:00:00+03:00" }, s), true);
  assert.equal(osymEskidi({ ok: false, son_basari: null }, s), true);
  assert.equal(osymEskidi({ ok: true, son_basari: null }, s), false);
  assert.equal(osymEskidi(undefined, s), false);
});
