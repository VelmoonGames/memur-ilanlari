// KPSS tercih kadroları sekmesi: ÖSYM'nin yayımladığı tablolar (data/osym.json).
// Üstteki saf fonksiyonlar node ile test edilir; tercihSekmesi yalnız tarayıcıda çalışır.
import { guvenliLink, katla, el } from "./app.js";
import { hatirla, kadroKaydet, unut } from "./kayit.js";

export const DUZEYLER = [
  ["ortaogretim", "Ortaöğretim (lise)"],
  ["onlisans", "Önlisans"],
  ["lisans", "Lisans"],
];
export const KADRO_BELGELERI = [
  ["surucu", "Sürücü belgesi", /sürücü belgesi/i],
  ["guvenlik", "Güvenlik görevlisi kartı", /özel güvenlik görevlisi kimlik/i],
  ["sertifika", "MEB onaylı sertifika", /MEB onaylı/i],
  ["dil", "Yabancı dil (YDS)", /\bYDS\b/],
];
const HER_BOLUM = { ortaogretim: "2001", onlisans: "3001", lisans: "4001" };
const ILK_HANE = { ortaogretim: "2", onlisans: "3", lisans: "4" };
const ERKEK = "1101", KADIN = "1103";
const SAYFA = 60;
const HATIRLANAN = { duzey: "ogrenim", bolum: "bolum", il: "sehir", cinsiyet: "cinsiyet" };

export function varsayilanTercih() {
  return { q: "", il: "", duzey: "", bolum: "", herBolum: false, cinsiyet: "", istihdam: "", belge: "" };
}

// Tercih "bekliyor" / "acik" / "bitti" / "yok". simdi: "2026-12-21T14:05" (Türkiye saati)
export function tercihHali(osym, simdi) {
  if (!osym?.acik) return "yok";
  if (simdi > osym.bitis) return "bitti";
  return simdi < osym.baslangic ? "bekliyor" : "acik";
}

// Site ara sıra bağlantıyı kesiyor: tek kaçan güncelleme için değil, 3 saattir okunamıyorsa uyar.
export function osymEskidi(osym, simdiMs) {
  return Boolean(osym) && !osym.ok && !(simdiMs - Date.parse(osym.son_basari) < 3 * 3600000);
}

// Yazılan bölümün ÖSYM'deki karşılıkları. Tam ad yazıldıysa yalnız o, değilse adında geçenler.
export function bolumBul(bolumler, metin) {
  const m = katla(metin);
  if (!m) return [];
  const adlar = Object.keys(bolumler);
  const tam = adlar.filter((a) => a.split(" / ").some((p) => katla(p) === m) || katla(a) === m);
  if (tam.length) return tam;
  const kelimeler = m.split(" ");
  return adlar.filter((a) => kelimeler.every((k) => katla(a).includes(k)));
}

// Adında yazılan geçen ama seçilmeyenler: "makine" → MAKİNE seçilir, MAKİNE MÜHENDİSLİĞİ benzerdir.
export function benzerBolumler(bolumler, metin, secilen) {
  const kelimeler = katla(metin).split(" ");
  return Object.keys(bolumler).filter((a) => !secilen.includes(a) && kelimeler.every((k) => katla(a).includes(k)));
}

export function ogrenimKodlari(k) {
  return k.nitelik.filter((n) => n[0] === ILK_HANE[k.duzey]);
}

export function kadroFiltrele(veri, f) {
  const kelimeler = katla(f.q).split(" ").filter(Boolean);
  const bolumler = f.duzey && f.bolum ? bolumBul(veri.bolumler[f.duzey], f.bolum) : [];
  const kodlar = bolumler.length
    ? new Set([HER_BOLUM[f.duzey], ...bolumler.flatMap((b) => veri.bolumler[f.duzey][b])]) : null;
  const belge = KADRO_BELGELERI.find(([k]) => k === f.belge)?.[2];
  return veri.kadrolar.filter((k) => {
    if (f.duzey && k.duzey !== f.duzey) return false;
    if (f.il && k.il !== f.il) return false;
    if (f.istihdam && k.istihdam !== f.istihdam) return false;
    if (f.cinsiyet === "kadin" && k.nitelik.includes(ERKEK)) return false;
    if (f.cinsiyet === "erkek" && k.nitelik.includes(KADIN)) return false;
    if (f.herBolum && !k.nitelik.includes(HER_BOLUM[k.duzey])) return false;
    if (kodlar) {
      const o = ogrenimKodlari(k);
      // Öğrenim kodu olmayan kadronun şartı kılavuzda yazar: gizlenmez.
      if (o.length && !o.some((n) => kodlar.has(n))) return false;
    }
    if (belge && !k.nitelik.some((n) => belge.test(veri.kodlar[n]))) return false;
    if (kelimeler.length) {
      const m = katla([k.unvan, k.kurum, k.il, k.ilce, k.birim, k.kod].join(" "));
      if (!kelimeler.every((x) => m.includes(x))) return false;
    }
    return true;
  }).sort((a, b) => a.il.localeCompare(b.il, "tr") || a.kurum.localeCompare(b.kurum, "tr") || a.kod.localeCompare(b.kod));
}

// Önceki dönemlerin benzer kadroları: düzey, unvan, öğrenim kodları ve cinsiyet şartı birebir aynı olanlar.
// Kod metni o dönemden beri değiştiyse kadro benzer sayılmaz. Dönen fonksiyon: kadro → yakından uzağa sıralı liste.
export function tabanKur(taban, kodlar) {
  const dizin = new Map();
  for (const [no, duzey, unvan, ogrenim, cinsiyet, kurum, il, puan] of taban.satirlar) {
    if (ogrenim.split(" ").some((n) => katla(taban.kodlar[no][n]) !== katla(kodlar[n]))) continue;
    const a = [duzey, unvan, ogrenim, cinsiyet].join("|");
    if (!dizin.has(a)) dizin.set(a, []);
    dizin.get(a).push({ donem: taban.donemler[no].ad, sinav: taban.donemler[no].sinav, no, kurum, il, puan });
  }
  return (k) => {
    const cinsiyet = k.nitelik.find((n) => n === ERKEK || n === KADIN) || "";
    const l = dizin.get([k.duzey, k.unvan, ogrenimKodlari(k).sort().join(" "), cinsiyet].join("|")) || [];
    const uzak = (x) => (x.kurum === k.kurum ? 0 : 2) + (x.il === k.il ? 0 : 1);
    return [...l].sort((a, b) => uzak(a) - uzak(b) || a.no - b.no || a.puan - b.puan);
  };
}

// ---------------------------------------------------------------- sayfa

// Kadrolar ve (varsa) eski taban puanlar. Taban puan dosyası yüklenemezse kadrolar yine gösterilir.
export async function kadroVerisiAl(osym) {
  const al = async (ad) => {
    const r = await fetch(`data/${ad}.json?t=${encodeURIComponent(osym.son_basari || "")}`);
    if (!r.ok) throw new Error(r.status);
    return r.json();
  };
  const [veri, taban] = await Promise.all([al("osym"), al("taban").catch(() => null)]);
  if (taban) veri.tabanBul = tabanKur(taban, veri.kodlar);
  return veri;
}

const puanYaz = (p) => p.toFixed(2).replace(".", ",");
const TABAN_SATIR = 6;

function tabanKutusu(k, veri) {
  if (!veri.tabanBul) return null;
  const l = veri.tabanBul(k);
  if (!l.length) return el("p", { class: "detay", text: "Önceki iki dönemde benzer kadro bulunamadı." });
  const p = l.map((x) => x.puan), en = Math.min(...p), cok = Math.max(...p);
  const ayrinti = l.slice(0, TABAN_SATIR).map((x) => `${puanYaz(x.puan)}: ${x.kurum}, ${x.il} (${x.donem})`);
  const kalan = l.length - ayrinti.length;
  return el("details", { class: "taban" },
    el("summary", {}, "Önceki taban puanlar: ", el("strong", { text: en === cok ? puanYaz(en) : `${puanYaz(en)} – ${puanYaz(cok)}` }), ` (${l.length} benzer kadro)`),
    kosulListesi(ayrinti),
    el("p", { text: `${kalan > 0 ? `Listede en yakın ${ayrinti.length} kadro var, ${kalan} kadro daha bulundu. ` : ""}Unvanı ve öğrenim şartı aynı kadrolara son yerleşenin puanı, ${[...new Set(l.map((x) => x.sinav))].join(" ve ")} puanıyla. Sınav ve adaylar değişti, bu yüzden yalnız fikir verir.` }));
}

const kisi = (l) => l.reduce((t, k) => t + k.adet, 0).toLocaleString("tr-TR");

function kosulListesi(metinler) {
  return el("ul", {}, ...metinler.map((m) => el("li", { text: m })));
}

export function kadroKarti(k, veri, kilavuz, islem) {
  kilavuz = guvenliLink(kilavuz);
  const ogrenim = ogrenimKodlari(k);
  const diger = k.nitelik.filter((n) => !ogrenim.includes(n));
  const bakiniz = diger.filter((n) => veri.kodlar[n].startsWith("Bakınız"));
  const sart = el("div", { class: "kosullar" });
  if (ogrenim.length > 3) {
    sart.append(el("details", {}, el("summary", { text: `Öğrenim: ${ogrenim.length} koşuldan biri yeterli, listeyi aç` }),
      kosulListesi(ogrenim.map((n) => veri.kodlar[n]))));
  } else if (ogrenim.length) {
    sart.append(el("p", { text: ogrenim.length > 1 ? "Öğrenim (biri yeterli):" : "Öğrenim:" }), kosulListesi(ogrenim.map((n) => veri.kodlar[n])));
  } else sart.append(el("p", { class: "eksik", text: "Öğrenim şartı kılavuzda yazıyor, oradan okuyun" }));
  const acik = diger.filter((n) => !bakiniz.includes(n));
  if (acik.length) sart.append(el("p", { text: "Ayrıca (hepsi gerekli):" }), kosulListesi(acik.map((n) => veri.kodlar[n])));
  if (bakiniz.length) {
    const p = el("p", {}, "Kılavuzda okunması gereken özel şart: ",
      bakiniz.map((n) => veri.kodlar[n].replace(/^.*?Özel Şartları\s*-?\s*/, "")).join("; "));
    if (kilavuz) p.append(" ", el("a", { href: kilavuz, target: "_blank", rel: "noopener noreferrer", text: "Kılavuzu aç ↗" }));
    sart.append(p);
  }
  const yer = [k.ilce && k.ilce !== k.il ? `${k.il} / ${k.ilce}` : k.il, k.birim].filter(Boolean).join(" · ");
  const detay = [k.istihdam === "MEMUR" ? "Memur (kadrolu)" : k.istihdam === "KİT SÖZLEŞMELİ PERSONEL" ? "KİT sözleşmeli" : "Sözleşmeli personel",
    k.teskilat && `Teşkilat: ${k.teskilat.toLocaleLowerCase("tr")}`, k.derece && `Derece: ${k.derece}`].filter(Boolean).join(" · ");
  return el("article", { class: "kart kadro" },
    el("div", { class: "takvim" }, el("span", { class: "gun", text: String(k.adet) }), el("span", { text: "kişi alınacak" })),
    el("div", {},
      el("div", { class: "etiketler" }, el("span", { class: "etiket", text: Object.fromEntries(DUZEYLER)[k.duzey] })),
      el("h3", { text: k.unvan }),
      el("p", { class: "baslik", text: k.kurum }),
      el("p", { class: "yer", text: yer }),
      sart,
      tabanKutusu(k, veri),
      el("p", { class: "detay", text: detay })),
    el("div", { class: "kod" }, "ÖSYM kodu", el("strong", { text: k.kod }), islem));
}

const tarihYaz = (s) => new Date(`${s}:00+03:00`).toLocaleString("tr-TR",
  { timeZone: "Europe/Istanbul", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });

// Sekme ilk açılışta kurulur; dönen fonksiyon arama kutusu değiştikçe çağrılır.
export async function tercihSekmesi(osym, simdi, f, degisti) {
  const $ = (id) => document.getElementById(id);
  const liste = $("t-liste"), sayac = $("t-sayac"), bilgi = $("t-bilgi"), daha = $("t-daha");
  const hal = tercihHali(osym, simdi);
  if (osymEskidi(osym, Date.now())) $("t-uyari").append(el("p", { class: "uyari", text: "ÖSYM şu an okunamıyor. Gösterilenler eski olabilir, ÖSYM'nin sitesinden kontrol edin." }));
  if (hal === "yok" || hal === "bitti") {
    $("t-filtre-kutu").hidden = true;
    sayac.textContent = "Şu an açık KPSS tercihi yok. Yeni tercih dönemi başlayınca kadrolar burada görünür.";
    return () => {};
  }
  let veri;
  try {
    veri = await kadroVerisiAl(osym);
  } catch {
    sayac.textContent = "Kadro listesi yüklenemedi. Sayfayı yenileyin.";
    return null;
  }
  const kilavuz = guvenliLink(veri.belgeler.kilavuz);
  const baglanti = (yazi, url) => el("a", { class: "dugme", href: url, target: "_blank", rel: "noopener noreferrer", text: `${yazi} ↗` });
  bilgi.append(
    el("h2", { text: `${veri.donem} tercihleri` }),
    el("p", { class: "sure", text: hal === "bekliyor" ? `Tercihler ${tarihYaz(veri.baslangic)} itibarıyla başlıyor.` : `Son tercih: ${tarihYaz(veri.bitis)}` }),
    el("p", { text: "Tercih, KPSS puanı olanlar içindir ve ÖSYM'nin sitesinde ÖSYM koduyla yapılır. Yerleştirme puan sırasına göre olur, bu yüzden taban puan önceden belli değildir. Kartlardaki önceki taban puanlar başka bir sınavın puanlarıdır, tercihinizi yalnız onlara göre yapmayın." }),
    el("div", { class: "baglantilar" }, baglanti("Tercihi ÖSYM AİS'te yap", "https://ais.osym.gov.tr/"), kilavuz && baglanti("Tercih kılavuzu", kilavuz)));

  for (const il of [...new Set(veri.kadrolar.map((k) => k.il))].sort((a, b) => a.localeCompare(b, "tr"))) $("t-il").append(el("option", { value: il, text: il }));
  for (const [k, ad] of DUZEYLER) $("t-duzey").append(el("option", { value: k, text: ad }));
  for (const [k, ad] of KADRO_BELGELERI) $("t-belge").append(el("option", { value: k, text: ad }));
  for (const t of [...new Set(veri.kadrolar.map((k) => k.istihdam))].sort()) $("t-istihdam").append(el("option", { value: t, text: t.toLocaleLowerCase("tr").replace(/^kit/, "KİT").replace(/^./, (c) => c.toLocaleUpperCase("tr")) }));

  const alanlar = { il: "t-il", duzey: "t-duzey", bolum: "t-bolum", cinsiyet: "t-cinsiyet", istihdam: "t-istihdam", belge: "t-belge" };
  const yansit = () => {
    for (const [ad, id] of Object.entries(alanlar)) $(id).value = f[ad];
    for (const ad of Object.keys(alanlar)) if (ad !== "bolum") f[ad] = $(alanlar[ad]).value; // geçersiz bağlantı değeri
    $("t-herbolum").checked = f.herBolum;
  };
  const bolumKur = () => {
    $("t-bolum").disabled = !f.duzey;
    $("t-bolumler").replaceChildren(...(f.duzey ? Object.keys(veri.bolumler[f.duzey]).map((b) => el("option", { value: b })) : []));
  };
  let gosterilen = SAYFA, sonuc = [];

  function bolumIpucu() {
    if (!f.duzey) return "Önce öğrenim düzeyini seçin.";
    if (!f.bolum.trim()) return f.duzey === "ortaogretim" ? "Alanınızı yazıp listeden seçin." : "Bölümünüzü yazıp listeden seçin.";
    const b = bolumBul(veri.bolumler[f.duzey], f.bolum);
    if (!b.length) return "Bu ad ÖSYM listesinde yok, bölüm filtresi uygulanmadı.";
    const ek = f.duzey === "ortaogretim" ? " Bazı kadrolar belli bir dal ister, karttaki şartı okuyun." : "";
    const benzer = benzerBolumler(veri.bolumler[f.duzey], f.bolum, b).length;
    const uyari = benzer ? ` Dikkat: adında bu geçen ${benzer} bölüm daha var, sizinki farklıysa listeden tam adını seçin.` : "";
    return b.length === 1 ? `Seçilen: ${b[0]}. Her bölüme açık kadrolar da gösteriliyor.${uyari}${ek}`
      : `Adında bu geçen ${b.length} bölümün hepsi gösteriliyor. Kesin sonuç için listeden kendi bölümünüzü seçin.`;
  }
  function listele() {
    const parca = [];
    let grup;
    for (const k of sonuc.slice(0, gosterilen)) {
      if (grup?.il !== k.il) {
        const hepsi = sonuc.filter((x) => x.il === k.il);
        grup = { il: k.il, dugum: el("section", { class: "grup" }, el("h2", {}, k.il, el("span", { text: `${hepsi.length} kadro, ${kisi(hepsi)} kişi` }))) };
        parca.push(grup.dugum);
      }
      grup.dugum.append(kadroKarti(k, veri, kilavuz, kadroKaydet(veri.donem, k)));
    }
    if (!parca.length) parca.push(el("p", { class: "bos", text: "Bu filtrelere uyan kadro yok." }));
    liste.replaceChildren(...parca);
    daha.hidden = sonuc.length <= gosterilen;
    daha.textContent = `Daha fazla göster (${sonuc.length - gosterilen} kadro kaldı)`;
  }
  function ciz() {
    gosterilen = SAYFA;
    sonuc = kadroFiltrele(veri, f);
    sayac.textContent = `${sonuc.length.toLocaleString("tr-TR")} kadro, ${kisi(sonuc)} kişi`;
    $("t-bolum-ipucu").textContent = bolumIpucu();
    const secili = [f.il, f.duzey, f.bolum, f.herBolum, f.cinsiyet, f.istihdam, f.belge].filter(Boolean).length;
    $("t-filtre-sayisi").textContent = secili ? `(${secili} seçili)` : "";
    $("t-temizle").hidden = !secili && !f.q;
    listele();
    degisti();
  }
  for (const [ad, id] of Object.entries(alanlar)) {
    $(id).addEventListener(ad === "bolum" ? "input" : "change", () => {
      f[ad] = $(id).value;
      if (HATIRLANAN[ad]) hatirla(HATIRLANAN[ad], f[ad]);
      if (ad === "duzey") { f.bolum = ""; $("t-bolum").value = ""; bolumKur(); }
      ciz();
    });
  }
  $("t-herbolum").addEventListener("change", () => { f.herBolum = $("t-herbolum").checked; ciz(); });
  daha.addEventListener("click", () => { gosterilen += SAYFA; listele(); });
  $("t-temizle").addEventListener("click", () => {
    Object.assign(f, varsayilanTercih());
    document.getElementById("q").value = "";
    unut();
    $("t-hatirla").hidden = true;
    yansit(); bolumKur(); ciz();
  });
  yansit(); bolumKur(); ciz();
  sayac.dataset.acik = "1";
  return ciz;
}
