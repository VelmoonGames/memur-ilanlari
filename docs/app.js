// Kamu ilan paneli — arama/filtre mantığı (saf fonksiyonlar, node ile test edilir)
// ve sayfa çizimi (yalnız tarayıcıda çalışır).

export const TURLER = [
  ["memur", "Memur / kadro"],
  ["sozlesmeli", "Sözleşmeli"],
  ["isci", "İşçi"],
  ["akademik", "Akademik"],
  ["diger", "Diğer"],
];
export const KAYNAKLAR = {
  kariyerkapisi: "Kariyer Kapısı",
  kamuilan: "kamuilan",
  iskur: "İŞKUR",
};
const KISITLAMA = {
  engelli: "Yalnız engelli adaylar",
  eski_hukumlu: "Yalnız eski hükümlü / TMY",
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
    turler: new Set(["memur", "sozlesmeli", "isci", "diger"]) };
}

function aramaMetni(i) {
  return katla([i.kurum, i.baslik, i.sehir, i.kategori_ham, i.tarih_ham].join(" "));
}

export function filtrele(ilanlar, f) {
  const kelimeler = katla(f.q).split(" ").filter(Boolean);
  const sehir = katla(f.sehir);
  return ilanlar.filter((i) => {
    if (i.bitis && i.bitis < f.bugun) return false; // bugün biten hâlâ görünür
    if (!f.turler.has(i.tur)) return false;
    if (i.kisitlama && !f.kisitli) return false;
    if (f.kaynak && !i.kaynaklar.some((k) => k.kaynak === f.kaynak)) return false;
    // Şehir bilgisi olan ilanda yalnız o şehir geçerli (kurum başka ilde olabilir);
    // olmayanda kurum adında şehir geçiyorsa (ör. "ANKARA ÜNİVERSİTESİ") eşleşir.
    if (sehir && (i.sehir ? katla(i.sehir) !== sehir : !katla(i.kurum).includes(sehir))) return false;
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

export function guvenliLink(url) {
  try {
    const u = new URL(url);
    return u.protocol === "https:" || u.protocol === "http:" ? url : null;
  } catch {
    return null;
  }
}

function tarihYaz(iso) {
  const [y, a, g] = iso.split("-").map(Number);
  return `${g} ${AYLAR[a - 1]} ${y}`;
}

function bugunIso() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

// ---------------------------------------------------------------- sayfa

function el(etiket, ozellik = {}, ...cocuklar) {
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
  let yazi = `${KAYNAKLAR[k.kaynak] || k.kaynak}'nda aç`;
  if (k.kaynak === "kamuilan") yazi = "kamuilan'da bul";
  if (k.kaynak === "iskur") yazi = "İŞKUR'da aç";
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

function kart(ilan, bugun, simdiMs) {
  const etiketler = el("div", { class: "etiketler" },
    el("span", { class: `etiket tur-${ilan.tur}`, text: Object.fromEntries(TURLER)[ilan.tur] || ilan.tur }));
  if (yeniMi(ilan, simdiMs)) etiketler.append(el("span", { class: "etiket yeni", text: "YENİ" }));
  if (ilan.kisitlama) etiketler.append(el("span", { class: "etiket kisit", text: KISITLAMA[ilan.kisitlama] || ilan.kisitlama }));

  const kalan = kalanGun(ilan, bugun);
  const saat = saatMetni(ilan.tarih_ham);
  let tarih;
  if (ilan.bitis) {
    const kalanYazi = kalan > 0 ? `${kalan} gün kaldı`
      : saat ? "bugün son gün" : "bugün son gün, kapanış saatini ilanda kontrol edin";
    tarih = el("p", { class: kalan <= 2 ? "tarih acil" : "tarih" },
      el("strong", { text: "Son başvuru: " }),
      `${tarihYaz(ilan.bitis)}${saat ? `, saat ${saat}` : ""} (${kalanYazi})`);
  } else {
    tarih = el("p", { class: "tarih bilinmiyor", text: "Son başvuru tarihi okunamadı: tarihi kaynakta kontrol edin." });
  }

  const detay = [];
  if (ilan.adet) detay.push(`${ilan.adet} kişi`);
  if (ilan.kategori_ham) detay.push(ilan.kategori_ham);
  else if (ilan.sehir) detay.push(ilan.sehir);
  if (ilan.kaynak === "iskur") detay.push(`İlan no: ${ilan.kaynak_id}`);

  const linkler = el("div", { class: "linkler" });
  for (const k of ilan.kaynaklar) {
    const d = linkDugmesi(k, ilan);
    if (d) linkler.append(d);
  }

  return el("article", { class: "kart" },
    etiketler,
    el("h3", { text: ilan.kurum }),
    el("p", { class: "baslik", text: ilan.baslik }),
    tarih,
    detay.length ? el("p", { class: "detay", text: detay.join(" · ") }) : null,
    linkler);
}

function durumCiz(veri, simdiMs) {
  const kutu = document.getElementById("durum");
  kutu.replaceChildren();
  const g = new Date(veri.guncelleme);
  const saatOnce = Math.floor((simdiMs - g.getTime()) / 3600000);
  kutu.append(el("p", {},
    el("strong", { text: "Son güncelleme: " }),
    `${g.getDate()} ${AYLAR[g.getMonth()]} ${String(g.getHours()).padStart(2, "0")}:${String(g.getMinutes()).padStart(2, "0")}`));
  if (saatOnce >= 3) {
    kutu.append(el("p", { class: "uyari", text: `Liste ${saatOnce} saattir güncellenmedi. Toplayan bilgisayar kapalı olabilir; yeni ilanlar eksik olabilir.` }));
  }
  const ul = el("ul", { class: "kaynak-durum" });
  for (const [ad, d] of Object.entries(veri.kaynak_durum)) {
    const isim = KAYNAKLAR[ad] || ad;
    if (d.ok) {
      ul.append(el("li", { class: "ok", text: `${isim}: ${d.adet} ilan` }));
    } else {
      const son = d.son_basari ? new Date(d.son_basari).toLocaleString("tr-TR", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }) : "hiç";
      ul.append(el("li", { class: "hata", text: `${isim} şu an okunamıyor. Gösterilen ilanları en son ${son} alındı.` }));
    }
  }
  ul.append(el("li", { class: "yok", text: "ilan.gov.tr listeye dahil değil" }));
  kutu.append(ul);
}

function filtreUrlden(f) {
  const p = new URLSearchParams(location.search);
  if (p.has("q")) f.q = p.get("q");
  if (p.has("sehir")) f.sehir = p.get("sehir");
  if (p.has("kaynak")) f.kaynak = p.get("kaynak");
  if (p.has("tur")) f.turler = new Set(p.get("tur").split(",").filter(Boolean));
  f.kisitli = p.get("kisitli") === "1";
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
  const s = p.toString();
  history.replaceState(null, "", s ? `?${s}` : location.pathname);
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
  const bugun = bugunIso();
  durumCiz(veri, simdiMs);

  const f = filtreUrlden({ ...varsayilanFiltre(), bugun });
  const q = document.getElementById("q");
  const sehir = document.getElementById("sehir");
  const kaynak = document.getElementById("kaynak");
  const kisitli = document.getElementById("kisitli");
  const turKutu = document.getElementById("turler");

  const sehirler = new Set();
  for (const i of veri.ilanlar) if (i.sehir) sehirler.add(i.sehir);
  for (const s of [...sehirler].sort((a, b) => a.localeCompare(b, "tr"))) sehir.append(el("option", { value: s, text: s }));
  for (const [k, ad] of Object.entries(KAYNAKLAR)) kaynak.append(el("option", { value: k, text: ad }));
  for (const [k, ad] of TURLER) {
    const cb = el("input", { type: "checkbox", value: k });
    cb.checked = f.turler.has(k);
    cb.addEventListener("change", () => {
      cb.checked ? f.turler.add(k) : f.turler.delete(k);
      ciz();
    });
    turKutu.append(el("label", { class: "secim" }, cb, ` ${ad}`));
  }
  q.value = f.q; sehir.value = f.sehir; kaynak.value = f.kaynak; kisitli.checked = f.kisitli;

  function ciz() {
    const sonuc = filtrele(veri.ilanlar, f);
    sayac.textContent = `${sonuc.length} ilan gösteriliyor`;
    liste.replaceChildren(...sonuc.map((i) => kart(i, bugun, simdiMs)));
    if (!sonuc.length) liste.append(el("p", { class: "bos", text: "Bu filtrelere uyan ilan yok." }));
    filtreUrlye(f);
  }
  q.addEventListener("input", () => { f.q = q.value; ciz(); });
  sehir.addEventListener("change", () => { f.sehir = sehir.value; ciz(); });
  kaynak.addEventListener("change", () => { f.kaynak = kaynak.value; ciz(); });
  kisitli.addEventListener("change", () => { f.kisitli = kisitli.checked; ciz(); });
  document.getElementById("temizle").addEventListener("click", () => {
    Object.assign(f, varsayilanFiltre());
    q.value = ""; sehir.value = ""; kaynak.value = ""; kisitli.checked = false;
    for (const cb of turKutu.querySelectorAll("input")) cb.checked = f.turler.has(cb.value);
    ciz();
  });
  ciz();
}

if (typeof document !== "undefined") baslat();
