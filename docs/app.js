// Kamu ilan paneli — arama/filtre mantığı (saf fonksiyonlar, node ile test edilir)
// ve sayfa çizimi (yalnız tarayıcıda çalışır).

import { DUZEYLER, tercihHali, tercihSekmesi, varsayilanTercih } from "./tercih.js";
import { hatirla, hatirlananYaz, ilanBilgisi, ilanKaydet, kayitliSekmesi, oku, sayiYaz, tercihBilgisi, unut } from "./kayit.js";

export const TURLER = [
  ["memur", "Memur / kadro"],
  ["sozlesmeli", "Sözleşmeli"],
  ["isci", "İşçi"],
  ["akademik", "Akademik"],
  ["diger", "Diğer"],
  ["duyuru", "İptal / düzeltme duyuruları"],
];
export const KAYNAKLAR = {
  kariyerkapisi: "Kariyer Kapısı",
  kamuilan: "kamuilan",
  iskur: "İŞKUR",
};
export const OGRENIM = [
  ["ilkogretim", "İlköğretim"],
  ["ortaogretim", "Ortaöğretim (lise)"],
  ["onlisans", "Önlisans"],
  ["lisans", "Lisans"],
  ["lisansustu", "Yüksek lisans / doktora"],
];
export const BELGELER = [
  ["ehliyet", "Ehliyet / SRC"],
  ["ustalik", "Ustalık / kalfalık"],
  ["myk", "Mesleki yeterlilik (MYK)"],
  ["bilgisayar", "Bilgisayar sertifikası"],
  ["dil", "Yabancı dil belgesi"],
  ["guvenlik", "Güvenlik görevlisi kartı"],
];
const KISITLAMA = {
  engelli: "Yalnız engelli adaylar",
  eski_hukumlu: "Yalnız eski hükümlü / TMY",
  kisitli: "Engelli / eski hükümlü kontenjanı: ilanı okuyun",
};
const AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
  "Eylül", "Ekim", "Kasım", "Aralık"];
const GUN_MS = 86400000;

// Türkçe harf farkını yok sayan karşılaştırma: "isparta" = "ISPARTA", "sofor" = "ŞOFÖR".
export function katla(s) {
  return (s || "").toLocaleLowerCase("tr")
    .replace(/ı/g, "i").replace(/ş/g, "s").replace(/ğ/g, "g")
    .replace(/ü/g, "u").replace(/ö/g, "o").replace(/ç/g, "c")
    .replace(/\s+/g, " ").trim();
}

export function varsayilanFiltre() {
  return { q: "", sehir: "", kaynak: "", kisitli: false,
    ogrenim: "", kpss: null, kpssYok: false, belge: "",
    turler: new Set(["memur", "sozlesmeli", "isci", "diger"]) };
}

function aramaMetni(i) {
  return katla([i.kurum, i.baslik, i.sehir, i.kategori_ham, i.tarih_ham].join(" "));
}

// Şart filtreleri yalnız EMİN olunca eler: okunamayan şart (null) hiçbir zaman ilanı gizlemez.
export function sartUygun(ilan, f) {
  const s = ilan.sartlar || {};
  if (f.ogrenim && s.ogrenim && !s.ogrenim.includes(f.ogrenim)) return false;
  if (f.kpss !== null && s.kpss?.durum === "puan" && s.kpss.min > f.kpss) return false;
  if (f.kpssYok && s.kpss && !["yok", "istege"].includes(s.kpss.durum)) return false;
  if (f.belge && s.belgeler && !s.belgeler.includes(f.belge)) return false;
  return true;
}

// "72,5" → 72.5; boş ya da 0–100 dışı → null (filtre uygulanmaz)
export function puanOku(metin) {
  const m = String(metin ?? "").trim().replace(",", ".");
  if (!/^\d{1,3}(\.\d+)?$/.test(m)) return null;
  const n = Number(m);
  return n <= 100 ? n : null;
}

// Karttaki şart satırları: [{ yazi, eksik }]
export function sartYazilari(ilan) {
  const s = ilan.sartlar || {};
  if (!s.ogrenim && !s.kpss && !s.belgeler) return [{ yazi: "Şartları okunamadı, ilana bakın", eksik: true }];
  const l = [];
  if (s.ogrenim) {
    const ad = Object.fromEntries(OGRENIM);
    l.push({ yazi: `${s.ogrenim_kesin ? "Öğrenim" : "İlanda geçen öğrenim"}: ${OGRENIM.filter(([k]) => s.ogrenim.includes(k)).map(([k]) => ad[k]).join(", ")}` });
  } else l.push({ yazi: "Öğrenim şartı okunamadı, ilana bakın", eksik: true });
  const k = s.kpss;
  if (!k) l.push({ yazi: "KPSS şartı okunamadı, ilana bakın", eksik: true });
  else if (k.durum === "yok") l.push({ yazi: "İlanda KPSS geçmiyor" });
  else if (k.durum === "istege") l.push({ yazi: "KPSS puanı olmayan da başvurabilir" });
  else if (k.durum === "ekpss") l.push({ yazi: "EKPSS (engelli sınavı) isteniyor" });
  else if (k.durum === "var") l.push({ yazi: "KPSS isteniyor, taban puanı ilanda" });
  else l.push({ yazi: k.min === k.max ? `KPSS: en az ${k.min}` : `KPSS: en az ${k.min}–${k.max}, kadroya göre` });
  if (s.belgeler?.length) {
    const ad = Object.fromEntries(BELGELER);
    l.push({ yazi: `İlanda geçen belge: ${s.belgeler.map((b) => ad[b] || b).join(", ")}` });
  }
  return l;
}

// Bugün biten ilan, kapanış saati geçmediyse hâlâ açıktır.
export function kapandi(i, bugun, saat) {
  if (!i.bitis || i.bitis > bugun) return false;
  if (i.bitis < bugun) return true;
  const kapanis = saat && saatMetni(i.tarih_ham);
  return Boolean(kapanis) && saat >= kapanis;
}

export function filtrele(ilanlar, f) {
  const kelimeler = katla(f.q).split(" ").filter(Boolean);
  const sehir = katla(f.sehir);
  return ilanlar.filter((i) => {
    if (kapandi(i, f.bugun, f.saat)) return false;
    if (!f.turler.has(i.tur)) return false;
    if (i.kisitlama && !f.kisitli) return false;
    if (!sartUygun(i, f)) return false;
    if (f.kaynak && !i.kaynaklar.some((k) => k.kaynak === f.kaynak)) return false;
    // Şehir bilgisi olan ilanda yalnız o şehir geçerli (kurum başka ilde olabilir);
    // olmayanda kurum adında şehir geçiyorsa (ör. "ANKARA ÜNİVERSİTESİ") eşleşir.
    if (sehir && (i.sehir ? katla(i.sehir) !== sehir : !tamKelime(katla(i.kurum), sehir))) return false;
    if (kelimeler.length) {
      const m = aramaMetni(i);
      if (!kelimeler.every((k) => m.includes(k))) return false;
    }
    return true;
  }).sort((a, b) => {
    if (!a.bitis !== !b.bitis) return a.bitis ? -1 : 1;
    return (a.bitis || "").localeCompare(b.bitis || "") || a.kurum.localeCompare(b.kurum, "tr");
  });
}

function tamKelime(metin, kelime) {
  return ` ${metin.replace(/[^a-z0-9]+/g, " ")} `.includes(` ${kelime} `);
}

// Tarih/saat her zaman Türkiye saatiyle (yurt dışındaki ya da saati yanlış telefonlar için).
export function turkiyeZamani(d) {
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Istanbul", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).formatToParts(d).map((x) => [x.type, x.value]));
  return { bugun: `${p.year}-${p.month}-${p.day}`, saat: `${p.hour}:${p.minute}` };
}

export function butonYazisi(k) {
  if (k.kaynak === "kamuilan") return "kamuilan'da bul";
  if (k.kaynak === "iskur") return "İŞKUR'da aç";
  let host = "";
  try { host = new URL(k.link).hostname.replace(/^www\./, ""); } catch { /* yok */ }
  if (k.kaynak === "kariyerkapisi" && host === "kariyerkapisi.gov.tr") return "Kariyer Kapısı'nda aç";
  return host ? `Başvuru sayfasını aç (${host})` : "İlanı aç";
}

export function yeniMi(ilan, simdiMs) {
  if (!ilan.ilk_gorulme) return false;
  return simdiMs - Date.parse(ilan.ilk_gorulme) <= GUN_MS;
}

export function kalanGun(ilan, bugun) {
  if (!ilan.bitis) return null;
  return Math.round((Date.parse(ilan.bitis) - Date.parse(bugun)) / GUN_MS);
}

// Kariyer Kapısı bitişi saatle verir; gün sonu (23:59) dışındaki saati göster.
export function saatMetni(tarihHam) {
  const m = /T(\d{2}):(\d{2})/.exec(tarihHam || "");
  if (!m || (m[1] === "23" && m[2] === "59") || (m[1] === "00" && m[2] === "00")) return null;
  return `${m[1]}:${m[2]}`;
}

// Listeyi kalan süreye göre bölümler; sıra korunur. Duyurular başvuru ilanı
// olmadığı için tarihleri ne olursa olsun en sonda, ayrı bölümde durur.
export function grupla(ilanlar, bugun) {
  const gruplar = [
    ["Bugün son gün", []],
    ["2 gün içinde bitiyor", []],
    ["7 gün içinde bitiyor", []],
    ["Daha sonra bitiyor", []],
    ["Son tarihi okunamayanlar", []],
    ["İptal ve düzeltme duyuruları", []],
  ];
  for (const i of ilanlar) {
    const k = kalanGun(i, bugun);
    const sira = i.tur === "duyuru" ? 5 : k === null ? 4 : k <= 0 ? 0 : k <= 2 ? 1 : k <= 7 ? 2 : 3;
    gruplar[sira][1].push(i);
  }
  return gruplar.filter(([, l]) => l.length).map(([ad, l]) => ({ ad, ilanlar: l }));
}

export function guvenliLink(url) {
  try {
    const u = new URL(url);
    return u.protocol === "https:" || u.protocol === "http:" ? url : null;
  } catch {
    return null;
  }
}

export function osymLinki(url) {
  try {
    return /(^|\.)osym\.gov\.tr$/.test(new URL(url).hostname);
  } catch {
    return false;
  }
}

// ---------------------------------------------------------------- sayfa

export function el(etiket, ozellik = {}, ...cocuklar) {
  const e = document.createElement(etiket);
  for (const [k, v] of Object.entries(ozellik)) {
    if (k === "class") e.className = v;
    else if (k === "text") e.textContent = v;
    else e.setAttribute(k, v);
  }
  for (const c of cocuklar) if (c) e.append(c);
  return e;
}

function linkDugmesi(k, ilan) {
  const url = guvenliLink(k.link);
  if (!url) return null;
  const yazi = butonYazisi(k);
  const a = el("a", { class: "dugme", href: url, target: "_blank", rel: "noopener noreferrer" },
    yazi + " ↗");
  const kutu = el("div", { class: "link" }, a);
  if (k.link_kalici === false) {
    kutu.append(el("small", { text: `Bu site ilanlara doğrudan link vermiyor. Açılan sayfada "${ilan.kurum}" ilanını bulun.` }));
  } else if (k.kaynak === "iskur") {
    kutu.append(el("small", { text: "Ayrıntı ve başvuru için İŞKUR girişi gerekir." }));
  }
  return kutu;
}

export function kart(ilan, bugun, simdiMs, tercihAcik, islem = null) {
  const etiketler = el("div", { class: "etiketler" },
    el("span", { class: `etiket tur-${ilan.tur}`, text: Object.fromEntries(TURLER)[ilan.tur] || ilan.tur }));
  if (yeniMi(ilan, simdiMs)) etiketler.append(el("span", { class: "etiket yeni", text: "YENİ" }));
  if (ilan.kisitlama) etiketler.append(el("span", { class: "etiket kisit", text: KISITLAMA[ilan.kisitlama] || ilan.kisitlama }));
  if (ilan.kurum_duyurusu) etiketler.append(el("span", { class: "etiket kisit", text: "Kurumun iptal/düzeltme duyurusu var: ilanı kontrol edin" }));

  const kalan = kalanGun(ilan, bugun);
  const saat = saatMetni(ilan.tarih_ham);
  let takvim, durum;
  if (ilan.tur === "duyuru") {
    takvim = el("div", { class: "takvim duyuru", text: "Başvuru ilanı değil" });
    durum = el("p", { class: "kalan duyuru", text: "Bu bir iptal / düzeltme / sonuç duyurusudur, başvuru ilanı değildir. Ayrıntı için duyuruyu okuyun." });
  } else if (ilan.bitis) {
    const [yil, ay, gun] = ilan.bitis.split("-").map(Number);
    const acil = kalan <= 2 ? " acil" : "";
    takvim = el("div", { class: `takvim${acil}` },
      el("span", { text: "Son başvuru" }),
      el("span", { class: "gun", text: String(gun) }),
      el("span", { text: `${AYLAR[ay - 1]} ${yil}` }));
    const kalanYazi = kalan > 0 ? `${kalan} gün kaldı`
      : saat ? "Bugün son gün" : "Bugün son gün, kapanış saatini ilanda kontrol edin";
    durum = el("p", { class: `kalan${acil}`, text: kalanYazi + (saat ? `, kapanış saati ${saat}` : "") });
  } else {
    takvim = el("div", { class: "takvim belirsiz", text: "Son tarih okunamadı" });
    durum = el("p", { class: "kalan belirsiz", text: "Son başvuru tarihi okunamadı: tarihi kaynakta kontrol edin." });
  }

  const detay = [];
  if (ilan.adet) detay.push(`${ilan.adet} kişi`);
  if (ilan.kategori_ham) detay.push(ilan.kategori_ham);
  else if (ilan.sehir) detay.push(ilan.sehir);
  if (ilan.kaynak === "iskur") detay.push(`İlan no: ${ilan.kaynak_id}`);

  const linkler = el("div", { class: "linkler" });
  if (tercihAcik && ilan.kaynaklar.some((k) => osymLinki(k.link))) {
    linkler.append(el("div", { class: "link" }, el("a", { class: "dugme", href: "?sekme=tercih", text: "KPSS tercih kadrolarına bak" })));
  }
  for (const k of ilan.kaynaklar) {
    const d = linkDugmesi(k, ilan);
    if (d) linkler.append(d);
  }
  if (islem) linkler.append(islem);

  return el("article", { class: "kart" },
    takvim,
    el("div", {},
      etiketler,
      el("h3", { text: ilan.kurum }),
      el("p", { class: "baslik", text: ilan.baslik }),
      durum,
      ilan.tur === "duyuru" ? null : el("ul", { class: "sartlar" },
        ...sartYazilari(ilan).map((s) => el("li", { class: s.eksik ? "eksik" : "", text: s.yazi }))),
      detay.length ? el("p", { class: "detay", text: detay.join(" · ") }) : null),
    linkler);
}

function durumCiz(veri, simdiMs) {
  const uyarilar = document.getElementById("uyarilar");
  const kaynaklar = document.getElementById("kaynaklar");
  const g = new Date(veri.guncelleme);
  const saatOnce = Math.floor((simdiMs - g.getTime()) / 3600000);
  document.getElementById("guncelleme").textContent =
    `Son güncelleme: ${g.getDate()} ${AYLAR[g.getMonth()]} ${String(g.getHours()).padStart(2, "0")}:${String(g.getMinutes()).padStart(2, "0")}`;
  if (saatOnce >= 3) {
    const sure = saatOnce >= 48 ? `${Math.floor(saatOnce / 24)} gündür` : `${saatOnce} saattir`;
    for (const kutu of [uyarilar, document.getElementById("t-uyari")]) {
      kutu.append(el("p", { class: "uyari", text: `Liste ${sure} güncellenmedi. Toplayan bilgisayar kapalı olabilir; yeni ilanlar eksik olabilir.` }));
    }
  }
  for (const [ad, d] of Object.entries(veri.kaynak_durum)) {
    const isim = KAYNAKLAR[ad] || ad;
    if (d.ok) {
      kaynaklar.append(el("li", { text: `${isim}: ${d.adet} ilan` }));
    } else {
      const son = d.son_basari ? new Date(d.son_basari).toLocaleString("tr-TR", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }) : "hiç";
      uyarilar.append(el("p", { class: "uyari", text: `${isim} şu an okunamıyor. Gösterilen ilanları en son ${son} alındı.` }));
      kaynaklar.append(el("li", { text: `${isim}: şu an okunamıyor` }));
    }
  }
  if (veri.osym?.acik) kaynaklar.append(el("li", { text: `ÖSYM ${veri.osym.donem} tercihi: ${veri.osym.adet.toLocaleString("tr-TR")} kadro` }));
  kaynaklar.append(el("li", { text: "ilan.gov.tr listeye dahil değil" }));
}

export function filtreUrlden(f, sorgu = location.search) {
  const p = new URLSearchParams(sorgu);
  if (p.has("q")) f.q = p.get("q");
  if (p.has("sehir")) f.sehir = p.get("sehir");
  if (p.has("kaynak")) f.kaynak = p.get("kaynak");
  if (p.has("tur")) f.turler = new Set(p.get("tur").split(",").filter(Boolean));
  f.kisitli = p.get("kisitli") === "1";
  if (OGRENIM.some(([k]) => k === p.get("ogrenim"))) f.ogrenim = p.get("ogrenim");
  if (BELGELER.some(([k]) => k === p.get("belge"))) f.belge = p.get("belge");
  f.kpss = puanOku(p.get("kpss"));
  f.kpssYok = p.get("kpssyok") === "1";
  return f;
}

function filtreUrlye(f) {
  const p = new URLSearchParams();
  if (f.q) p.set("q", f.q);
  if (f.sehir) p.set("sehir", f.sehir);
  if (f.kaynak) p.set("kaynak", f.kaynak);
  const vars = [...varsayilanFiltre().turler].sort().join(",");
  const tur = [...f.turler].sort().join(",");
  if (tur !== vars) p.set("tur", tur);
  if (f.kisitli) p.set("kisitli", "1");
  if (f.ogrenim) p.set("ogrenim", f.ogrenim);
  if (f.kpss !== null) p.set("kpss", f.kpss);
  if (f.kpssYok) p.set("kpssyok", "1");
  if (f.belge) p.set("belge", f.belge);
  adresYaz(p);
}

function adresYaz(p) {
  const s = p.toString();
  history.replaceState(null, "", s ? `?${s}` : location.pathname);
}

const dar = typeof matchMedia === "undefined" ? null : matchMedia("(max-width: 800px)");

// Telefonda filtreler kapalı başlar; kaç filtrenin açık olduğu başlıkta yazar.
function telefondaKapat(panel) {
  const ayarla = () => { panel.open = !dar.matches; };
  dar.addEventListener("change", ayarla);
  ayarla();
}

// Filtre değişince, liste aşağı kaydırılmışsa sonuçların başına dön.
function sonucBasinaDon(bolum, panel) {
  const ust = document.querySelector(".arama").offsetHeight;
  const fark = bolum.querySelector(".sonuc").getBoundingClientRect().top - ust;
  const telefondaFiltreAcik = dar.matches && panel.contains(document.activeElement);
  if (fark < 0 && !telefondaFiltreAcik) scrollBy(0, fark - 8);
}

async function tercihAc(osym, simdi) {
  document.title = "KPSS Tercih Kadroları";
  document.getElementById("ilan-bolumu").hidden = true;
  const bolum = document.getElementById("tercih-bolumu");
  bolum.hidden = false;
  document.getElementById("sekme-ilan").removeAttribute("aria-current");
  document.getElementById("sekme-tercih").setAttribute("aria-current", "page");
  const f = tercihUrlden(varsayilanTercih());
  const sade = [...new URLSearchParams(location.search).keys()].every((k) => k === "sekme");
  const hatirlanan = sade ? tercihBilgisi(oku().bilgi) : {};
  Object.assign(f, hatirlanan);
  const q = document.getElementById("q");
  q.placeholder = "Unvan, kurum, şehir ya da ÖSYM kodu ara";
  q.setAttribute("aria-label", "Kadrolarda ara");
  q.value = f.q;
  let hazir = false;
  const ciz = await tercihSekmesi(osym, simdi, f, () => {
    tercihUrlye(f);
    if (hazir) sonucBasinaDon(bolum, document.getElementById("t-filtreler"));
  });
  hazir = true;
  if (ciz && document.getElementById("t-sayac").dataset.acik) {
    const yazi = [Object.fromEntries(DUZEYLER)[hatirlanan.duzey], hatirlanan.bolum, hatirlanan.il,
      hatirlanan.cinsiyet && (hatirlanan.cinsiyet === "kadin" ? "kadın" : "erkek")].filter(Boolean);
    hatirlananYaz(document.getElementById("t-hatirla"), yazi, () => document.getElementById("t-temizle").click());
  }
  if (ciz) q.addEventListener("input", () => { f.q = q.value; ciz(); });
}

const TERCIH_ALANLARI = ["q", "il", "duzey", "bolum", "cinsiyet", "istihdam", "belge"];

function tercihUrlden(f) {
  const p = new URLSearchParams(location.search);
  for (const k of TERCIH_ALANLARI) f[k] = p.get(k) || "";
  if (!DUZEYLER.some(([k]) => k === f.duzey)) f.duzey = "";
  f.herBolum = p.get("herbolum") === "1";
  return f;
}

function tercihUrlye(f) {
  const p = new URLSearchParams({ sekme: "tercih" });
  for (const k of TERCIH_ALANLARI) if (f[k]) p.set(k, f[k]);
  if (f.herBolum) p.set("herbolum", "1");
  adresYaz(p);
}

async function baslat() {
  const liste = document.getElementById("liste");
  const sayac = document.getElementById("sayac");
  let veri;
  try {
    const r = await fetch(`data/ilanlar.json?t=${Date.now()}`, { cache: "no-store" });
    if (!r.ok) throw new Error(r.status);
    veri = await r.json();
  } catch (e) {
    sayac.textContent = "İlan listesi yüklenemedi. Sayfayı yenileyin.";
    return;
  }
  const simdiMs = Date.now();
  const { bugun, saat } = turkiyeZamani(new Date());
  durumCiz(veri, simdiMs);
  sayiYaz();

  const simdi = `${bugun}T${saat}`;
  const hal = tercihHali(veri.osym, simdi);
  const sekme = new URLSearchParams(location.search).get("sekme");
  const tercihte = sekme === "tercih";
  if (hal === "acik" || hal === "bekliyor") document.getElementById("sekme-tercih").append(el("span", { text: veri.osym.adet.toLocaleString("tr-TR") }));
  if (sekme === "kayitli") {
    document.title = "Kaydettiklerim";
    document.getElementById("ilan-bolumu").hidden = true;
    document.querySelector(".arama").hidden = true;
    document.getElementById("kayitli-bolumu").hidden = false;
    document.getElementById("sekme-ilan").removeAttribute("aria-current");
    document.getElementById("sekme-kayitli").setAttribute("aria-current", "page");
    await kayitliSekmesi(veri, simdi, bugun, saat, simdiMs);
    return;
  }
  telefondaKapat(document.getElementById(tercihte ? "t-filtreler" : "filtreler"));
  if (tercihte) {
    await tercihAc(veri.osym, simdi);
    return;
  }

  const f = filtreUrlden({ ...varsayilanFiltre(), bugun, saat });
  const hatirlanan = location.search ? null : ilanBilgisi(oku().bilgi);
  if (hatirlanan) Object.assign(f, hatirlanan);
  const q = document.getElementById("q");
  const sehir = document.getElementById("sehir");
  const kaynak = document.getElementById("kaynak");
  const kisitli = document.getElementById("kisitli");
  const turKutu = document.getElementById("turler");
  const ogrenim = document.getElementById("ogrenim");
  const kpss = document.getElementById("kpss");
  const kpssYok = document.getElementById("kpssyok");
  const belge = document.getElementById("belge");
  for (const [k, ad] of OGRENIM) ogrenim.append(el("option", { value: k, text: ad }));
  for (const [k, ad] of BELGELER) belge.append(el("option", { value: k, text: ad }));

  const sehirler = new Set();
  for (const i of veri.ilanlar) if (i.sehir) sehirler.add(i.sehir);
  if (f.sehir) sehirler.add(f.sehir); // bugün ilanı olmayan şehir de seçili görünsün
  for (const s of [...sehirler].sort((a, b) => a.localeCompare(b, "tr"))) sehir.append(el("option", { value: s, text: s }));
  for (const [k, ad] of Object.entries(KAYNAKLAR)) kaynak.append(el("option", { value: k, text: ad }));
  for (const [k, ad] of TURLER) {
    const cb = el("input", { type: "checkbox", value: k });
    cb.checked = f.turler.has(k);
    cb.addEventListener("change", () => {
      cb.checked ? f.turler.add(k) : f.turler.delete(k);
      yenile();
    });
    turKutu.append(el("label", { class: "cip" }, cb, el("span", { text: ad })));
  }
  q.value = f.q; sehir.value = f.sehir; kaynak.value = f.kaynak; kisitli.checked = f.kisitli;
  ogrenim.value = f.ogrenim; belge.value = f.belge; kpssYok.checked = f.kpssYok;
  kpss.value = f.kpss === null ? "" : String(f.kpss).replace(".", ",");

  const panel = document.getElementById("filtreler");
  const filtreSayisi = document.getElementById("filtre-sayisi");
  const temizle = document.getElementById("temizle");

  function ciz() {
    const sonuc = filtrele(veri.ilanlar, f);
    sayac.textContent = `${sonuc.length} ilan gösteriliyor`;
    liste.replaceChildren(...grupla(sonuc, bugun).map((g) => el("section", { class: "grup" },
      el("h2", {}, g.ad, el("span", { text: `${g.ilanlar.length} ${g.ilanlar[0].tur === "duyuru" ? "duyuru" : "ilan"}` })),
      ...g.ilanlar.map((i) => kart(i, bugun, simdiMs, hal === "acik", i.tur === "duyuru" ? null : ilanKaydet(i))))));
    if (!sonuc.length) liste.append(el("p", { class: "bos", text: "Bu filtrelere uyan ilan yok." }));
    const varsayilan = [...varsayilanFiltre().turler].sort().join();
    const secili = [f.sehir, f.kaynak, f.kisitli, f.ogrenim, f.kpss !== null, f.kpssYok, f.belge, [...f.turler].sort().join() !== varsayilan].filter(Boolean).length;
    filtreSayisi.textContent = secili ? `(${secili} seçili)` : "";
    temizle.hidden = !secili && !f.q;
    filtreUrlye(f);
  }
  function yenile() {
    ciz();
    sonucBasinaDon(document.getElementById("ilan-bolumu"), panel);
  }
  q.addEventListener("input", () => { f.q = q.value; yenile(); });
  sehir.addEventListener("change", () => { f.sehir = sehir.value; hatirla("sehir", f.sehir); yenile(); });
  kaynak.addEventListener("change", () => { f.kaynak = kaynak.value; yenile(); });
  kisitli.addEventListener("change", () => { f.kisitli = kisitli.checked; yenile(); });
  ogrenim.addEventListener("change", () => { f.ogrenim = ogrenim.value; hatirla("ogrenim", f.ogrenim); yenile(); });
  belge.addEventListener("change", () => { f.belge = belge.value; yenile(); });
  kpssYok.addEventListener("change", () => { f.kpssYok = kpssYok.checked; yenile(); });
  kpss.addEventListener("input", () => {
    f.kpss = puanOku(kpss.value);
    hatirla("kpss", f.kpss);
    kpss.setAttribute("aria-invalid", String(Boolean(kpss.value.trim()) && f.kpss === null));
    yenile();
  });
  temizle.addEventListener("click", () => {
    Object.assign(f, varsayilanFiltre());
    q.value = ""; sehir.value = ""; kaynak.value = ""; kisitli.checked = false;
    ogrenim.value = ""; belge.value = ""; kpss.value = ""; kpssYok.checked = false;
    kpss.removeAttribute("aria-invalid");
    for (const cb of turKutu.querySelectorAll("input")) cb.checked = f.turler.has(cb.value);
    unut();
    document.getElementById("hatirla").hidden = true;
    ciz();
  });
  if (hatirlanan) {
    hatirlananYaz(document.getElementById("hatirla"), [Object.fromEntries(OGRENIM)[f.ogrenim],
      f.kpss !== null && `KPSS ${kpss.value}`, f.sehir].filter(Boolean), () => temizle.click());
  }
  ciz();
}

if (typeof document !== "undefined") baslat();
