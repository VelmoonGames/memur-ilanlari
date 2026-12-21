// Bu cihazda saklananlar: kaydedilen ilanlar/kadrolar ve hatırlanan arama bilgileri.
// Hiçbiri sunucuya gitmez (localStorage). Üstteki saf fonksiyonlar node ile test edilir.
import { el, kapandi, kart } from "./app.js";
import { kadroKarti, tercihHali } from "./tercih.js";

const ANAHTAR = "memur-panel";
const BILGI = ["ogrenim", "kpss", "sehir", "bolum", "cinsiyet"];
const DUZEY = ["ortaogretim", "onlisans", "lisans"];

// Bozuk ya da elle değiştirilmiş kayıt sayfayı bozmasın: yalnız beklenen alanlar alınır.
export function cozumle(metin) {
  let v;
  try { v = JSON.parse(metin); } catch { v = null; }
  const liste = (l, uygun) => (Array.isArray(l) ? l.filter((x) => x && uygun(x)) : []);
  const bilgi = {};
  for (const k of BILGI) if (v?.bilgi?.[k] && ["string", "number"].includes(typeof v.bilgi[k])) bilgi[k] = v.bilgi[k];
  return {
    ilan: liste(v?.ilan, (x) => Array.isArray(x.anahtarlar) && x.anahtarlar.length),
    kadro: liste(v?.kadro, (x) => x.kod && x.donem),
    bilgi,
  };
}

const anahtarlar = (ilan) => ilan.kaynaklar.map((k) => k.anahtar);

// Aynı ilan sonradan ikinci bir sitede de çıkarsa ana kaynağı değişebilir: herhangi bir anahtar yeter.
export function ilanBul(kayit, ilan) {
  const a = anahtarlar(ilan);
  return kayit.ilan.find((x) => x.anahtarlar.some((k) => a.includes(k)));
}

export function ilanDegistir(kayit, ilan) {
  const eski = ilanBul(kayit, ilan);
  return { ...kayit, ilan: eski ? kayit.ilan.filter((x) => x !== eski)
    : [...kayit.ilan, { anahtarlar: anahtarlar(ilan), kurum: ilan.kurum, baslik: ilan.baslik, bitis: ilan.bitis }] };
}

const ayniKadro = (donem, kod) => (x) => x.donem === donem && x.kod === kod;

export function kadroBul(kayit, donem, kod) {
  return kayit.kadro.find(ayniKadro(donem, kod));
}

export function kadroDegistir(kayit, donem, k) {
  const eski = kadroBul(kayit, donem, k.kod);
  return { ...kayit, kadro: eski ? kayit.kadro.filter((x) => x !== eski)
    : [...kayit.kadro, { donem, kod: k.kod, unvan: k.unvan, kurum: k.kurum, il: k.il }] };
}

// Tercih sırası: yon -1 yukarı, +1 aşağı. Yalnız aynı dönemin kadroları arasında yer değişir.
export function kadroTasi(kayit, donem, kod, yon) {
  const l = [...kayit.kadro];
  const yerler = l.map((x, i) => [x, i]).filter(([x]) => x.donem === donem).map(([, i]) => i);
  const sira = yerler.findIndex((i) => l[i].kod === kod);
  const a = yerler[sira], b = yerler[sira + yon];
  if (a === undefined || b === undefined) return kayit;
  [l[a], l[b]] = [l[b], l[a]];
  return { ...kayit, kadro: l };
}

// Kaydedilenler güncel listeyle eşlenir: açık olanlar (son günü yaklaşan önce) ve listeden düşenler.
export function ilanlariAyir(kayit, ilanlar, bugun, saat) {
  const acik = [], biten = [];
  for (const x of kayit.ilan) {
    const ilan = ilanlar.find((i) => i.kaynaklar.some((k) => x.anahtarlar.includes(k.anahtar)));
    if (ilan && !kapandi(ilan, bugun, saat)) { if (!acik.includes(ilan)) acik.push(ilan); }
    else biten.push({ kayit: x, sure: Boolean((ilan?.bitis ?? x.bitis) && kapandi(ilan || x, bugun, saat)) });
  }
  acik.sort((a, b) => (a.bitis || "9999").localeCompare(b.bitis || "9999"));
  return { acik, biten };
}

export function kodMetni(kadrolar) {
  return kadrolar.map((k, i) => `${i + 1}. ${k.kod} - ${k.unvan}, ${k.kurum}, ${k.il}`).join("\n");
}

// Değişen tek alanı hatırlar: gönderilen bağlantıdan gelen diğer filtreler kişinin bilgisine karışmaz.
export function bilgiDegistir(bilgi, alan, deger) {
  const b = { ...bilgi };
  if (alan === "ogrenim" && deger !== b.ogrenim) delete b.bolum; // bölüm listesi düzeye bağlı
  if (deger === "" || deger === null) delete b[alan];
  else b[alan] = deger;
  return b;
}

export const ilanBilgisi = (b) => ({ ogrenim: b.ogrenim || "", sehir: b.sehir || "",
  kpss: typeof b.kpss === "number" ? b.kpss : null });

export function tercihBilgisi(b) {
  const duzey = DUZEY.includes(b.ogrenim) ? b.ogrenim : "";
  return { duzey, bolum: duzey ? b.bolum || "" : "", il: b.sehir || "", cinsiyet: b.cinsiyet || "" };
}

// ---------------------------------------------------------------- tarayıcı

export function oku() {
  try { return cozumle(localStorage.getItem(ANAHTAR)); } catch { return cozumle(null); }
}

// Her yazıştan önce yeniden okunur: başka sekmede kaydedilen kaybolmaz.
export function guncelle(degistir) {
  const yeni = degistir(oku());
  try { localStorage.setItem(ANAHTAR, JSON.stringify(yeni)); } catch { return false; }
  sayiYaz();
  return true;
}

export function hatirla(alan, deger) {
  guncelle((k) => ({ ...k, bilgi: bilgiDegistir(k.bilgi, alan, deger) }));
}

export function unut() {
  guncelle((k) => ({ ...k, bilgi: {} }));
}

export function hatirlananYaz(kutu, parcalar, temizle) {
  if (!parcalar.length) return;
  const b = el("button", { type: "button", text: "Unut, hepsini göster" });
  b.addEventListener("click", temizle);
  kutu.replaceChildren(el("p", {}, "Hatırlanan bilgilerinize göre süzüldü: ", el("strong", { text: parcalar.join(", ") })), b);
  kutu.hidden = false;
}

export function sayiYaz() {
  const k = oku();
  const n = k.ilan.length + k.kadro.length;
  document.getElementById("kayitli-sayi").textContent = n ? String(n) : "";
}

function kaydetDugmesi(ad, kayitliMi, degistir) {
  const b = el("button", { type: "button", class: "kaydet" });
  const yaz = () => {
    const var_ = kayitliMi(oku());
    b.textContent = var_ ? "★ Kaydedildi" : "☆ Kaydet";
    b.setAttribute("aria-pressed", String(var_));
    b.setAttribute("aria-label", `${var_ ? "Kaydedildi" : "Kaydet"}: ${ad}`);
  };
  b.addEventListener("click", () => {
    if (guncelle(degistir)) yaz();
    else b.textContent = "Tarayıcı izin vermiyor";
  });
  yaz();
  return b;
}

export function ilanKaydet(ilan) {
  return kaydetDugmesi(`${ilan.kurum}, ${ilan.baslik}`, (k) => Boolean(ilanBul(k, ilan)), (k) => ilanDegistir(k, ilan));
}

export function kadroKaydet(donem, kadro) {
  return kaydetDugmesi(`${kadro.kod}, ${kadro.unvan}`, (k) => Boolean(kadroBul(k, donem, kadro.kod)), (k) => kadroDegistir(k, donem, kadro));
}

function dugme(yazi, tikla, ozellik = {}) {
  const b = el("button", { type: "button", text: yazi, ...ozellik });
  b.addEventListener("click", tikla);
  return b;
}

async function kopyala(metin, b) {
  const eski = b.textContent;
  try {
    await navigator.clipboard.writeText(metin);
    b.textContent = "Kopyalandı";
  } catch {
    b.textContent = "Kopyalanamadı, elle seçin";
  }
  setTimeout(() => { b.textContent = eski; }, 2500);
}

export async function kayitliSekmesi(veri, simdi, bugun, saat, simdiMs) {
  const kutu = document.getElementById("k-liste");
  const osym = veri.osym;
  const hal = tercihHali(osym, simdi);
  let kadroVeri = null, kadroHata = false;
  if (oku().kadro.some((k) => k.donem === osym?.donem) && hal !== "yok" && hal !== "bitti") {
    try {
      const r = await fetch(`data/osym.json?t=${encodeURIComponent(osym.son_basari || "")}`);
      if (!r.ok) throw new Error(r.status);
      kadroVeri = await r.json();
    } catch { kadroHata = true; }
  }

  const satir = (baslik, alt, neden, sil) => el("div", { class: "biten" },
    el("div", {}, el("strong", { text: baslik }), el("p", { text: alt }), el("p", { class: "neden", text: neden })), sil);

  // Kaldırılan geri alınabilir: yanlış dokunuş tercih sırasını bozmasın.
  function kaldir(ad, degistir) {
    const onceki = oku();
    guncelle(degistir);
    ciz();
    const geri = dugme("Geri al", () => {
      guncelle((k) => ({ ...k, ilan: onceki.ilan, kadro: onceki.kadro }));
      document.getElementById("k-geri").replaceChildren();
      ciz();
    });
    document.getElementById("k-geri").replaceChildren(el("span", { text: `Kaldırıldı: ${ad}` }), geri);
    geri.focus();
  }

  function kadroBolumu(kayit) {
    const bu = kayit.kadro.filter((k) => k.donem === osym?.donem && hal !== "yok" && hal !== "bitti");
    const eski = kayit.kadro.filter((k) => !bu.includes(k));
    const parca = [];
    const sil = (k) => dugme("Kaldır", () => kaldir(`${k.kod}, ${k.unvan}`, (x) => ({ ...x, kadro: x.kadro.filter((y) => !(y.donem === k.donem && y.kod === k.kod)) })),
      { "aria-label": `Kaldır: ${k.kod}, ${k.unvan}` });
    if (bu.length) {
      const guncel = bu.map((k) => [k, kadroVeri?.kadrolar.find((x) => x.kod === k.kod)]);
      const kodlar = kadroVeri ? guncel.filter(([, g]) => g).map(([, g]) => g) : bu;
      const b = dugme("Kodları sırayla kopyala", () => kopyala(kodMetni(kodlar), b));
      parca.push(el("h2", {}, "Tercih kadroları", el("span", { text: `${bu.length} kadro, ${osym.donem}` })),
        el("p", { class: "aciklama", text: "Sıralamayı oklarla değiştirin. Buradaki sıra yalnız sizin notunuzdur; tercihi ÖSYM AİS'te kodları tek tek girerek yapmanız gerekir." }),
        el("div", { class: "islem" }, b, el("a", { class: "dugme", href: "https://ais.osym.gov.tr/", target: "_blank", rel: "noopener noreferrer", text: "ÖSYM AİS'i aç ↗" })));
      if (kadroHata) parca.push(el("p", { class: "uyari", text: "Kadroların ayrıntısı yüklenemedi. Sayfayı yenileyin." }));
      guncel.forEach(([k, g], i) => {
        const tasi = (yon, yazi, ad, son) => {
          const t = dugme(yazi, () => {
            guncelle((x) => kadroTasi(x, k.donem, k.kod, yon));
            ciz();
            const yeni = [...kutu.querySelectorAll(`[data-kod="${k.kod}"]`)];
            (yeni.find((y) => y.dataset.yon === String(yon) && !y.disabled) || yeni.find((y) => !y.disabled))?.focus();
          }, { "aria-label": `${ad}: ${k.kod}, ${k.unvan}`, "data-kod": k.kod, "data-yon": String(yon) });
          t.disabled = son;
          return t;
        };
        const islem = el("div", { class: "sirala" }, el("strong", { text: `${i + 1}. sıra` }),
          tasi(-1, "↑", "Yukarı taşı", i === 0), tasi(1, "↓", "Aşağı taşı", i === guncel.length - 1), sil(k));
        parca.push(g ? kadroKarti(g, kadroVeri, kadroVeri.belgeler.kilavuz, islem)
          : satir(`${k.kod} ${k.unvan}`, `${k.kurum}, ${k.il}`, kadroVeri ? "Bu kadro ÖSYM'nin listesinde artık yok, kılavuzu kontrol edin." : "", islem));
      });
    }
    if (eski.length) {
      parca.push(el("h2", {}, "Tercihi kapanan kadrolar", el("span", { text: `${eski.length} kadro` })),
        ...eski.map((k) => satir(`${k.kod} ${k.unvan}`, `${k.kurum}, ${k.il}`, `${k.donem} tercihi kapandı.`, sil(k))));
    }
    return parca.length ? el("section", { class: "grup" }, ...parca) : null;
  }

  function ilanBolumleri(kayit) {
    const { acik, biten } = ilanlariAyir(kayit, veri.ilanlar, bugun, saat);
    const sil = (ad, uyan) => dugme("Kaldır", () => kaldir(ad, (x) => ({ ...x, ilan: x.ilan.filter((y) => !uyan(y)) })), { "aria-label": `Kaldır: ${ad}` });
    return [
      acik.length && el("section", { class: "grup" }, el("h2", {}, "İlanlar", el("span", { text: `${acik.length} ilan` })),
        ...acik.map((i) => kart(i, bugun, simdiMs, hal === "acik", sil(i.kurum, (y) => y.anahtarlar.some((a) => anahtarlar(i).includes(a)))))),
      biten.length && el("section", { class: "grup" }, el("h2", {}, "Kapanan ilanlar", el("span", { text: `${biten.length} ilan` })),
        ...biten.map(({ kayit: x, sure }) => satir(x.kurum, x.baslik,
          sure ? "Başvuru süresi bitti." : "Listede artık yok: kaldırılmış ya da değiştirilmiş olabilir, kurumun sayfasına bakın.",
          sil(x.kurum, (y) => y.anahtarlar.join() === x.anahtarlar.join())))),
    ];
  }

  function ciz() {
    const kayit = oku();
    const parca = [kadroBolumu(kayit), ...ilanBolumleri(kayit)].filter(Boolean);
    kutu.replaceChildren(...(parca.length ? parca : [el("p", { class: "bos", text: "Henüz bir şey kaydetmediniz. İlan ya da kadro kartındaki \"☆ Kaydet\" düğmesine basın, burada toplanır." })]));
  }
  ciz();
  addEventListener("storage", () => { sayiYaz(); ciz(); });
}
