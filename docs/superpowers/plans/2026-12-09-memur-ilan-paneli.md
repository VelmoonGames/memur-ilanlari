# Memur İlan Paneli Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dört resmi siteden kamu personel ilanlarını saatte bir toplayıp GitHub Pages'te aranabilir/filtrelenebilir tek sayfada göstermek.

**Architecture:** Python toplayıcı (`toplayici/`) her kaynağı ayrı modülle okur, ilanları ortak `Ilan` yapısına çevirir, tekrarları muhafazakâr kurallarla birleştirir, önceki veriyle harmanlayıp `docs/data/ilanlar.json` yazar ve git ile iter. Statik sayfa (`docs/index.html` + `docs/app.js`) JSON'u okuyup tarayıcıda arama/filtre yapar. Windows Görev Zamanlayıcı saatte bir `calistir.py`'yi çalıştırır.

**Tech Stack:** Python 3.15, requests, beautifulsoup4, pytest; düz HTML/CSS/JS (çerçevesiz); GitHub Pages (`/docs` klasöründen); PowerShell `Register-ScheduledTask`.

**Spec:** `docs/superpowers/specs/2026-12-09-memur-ilan-paneli-design.md`

## Global Constraints

- Her ilanın `link`'i kaynak sayfadan okunmuş mutlak URL'dir; asla tahminle kurulmaz. Link okunamazsa ilan atılır.
- Tarih okunamazsa `None` kalır; sayfada "Tarihi kaynakta kontrol et" yazar. Ham tarih metni `tarih_ham` alanında her zaman saklanır.
- Emin olunmayan durumda iki ilan birleştirilmez.
- Bir kaynak hata verirse diğerleri devam eder; o kaynağın önceki ilanları korunur, `kaynak_durum` içinde hata ve son başarılı saat yazılır.
- Sayfada sabit not: "Bu sayfa resmi değildir. Başvurmadan önce ilanın asıl sayfasını mutlaka okuyun."
- Akademik tür varsayılan gizli.
- Kaynaklara istekler arası en az 1 sn bekleme; kaynak başına en fazla 30 sayfa isteği; User-Agent: `Mozilla/5.0 (Windows NT 10.0; Win64; x64) memur-ilan-paneli/1.0`.
- Proje kökü: `C:\Projeler\memur-ilanlari`. Repo adı: `memur-ilanlari`, herkese açık.

## Review Focus

1. Yıl içermeyen tarih ("9 Aralık - 23 Aralık", Aralık–Ocak geçişi) → doğru yıl; `test_yil_gecisi` (Task 2).
2. Kaynak sayfa yapısı değişip hiç ilan okunamazsa → bu "hata" sayılır, eski veri silinmez; `test_bos_sonuc_hata_sayilir` (Task 6).
3. Aynı kurumdan aynı gün biten farklı unvanlı ilanlar (Gelir İdaresi: hizmetli/şoför/tekniker) → birleşmez; `test_ayni_kurum_farkli_unvan_birlesmez` (Task 5).
4. Bitiş tarihi bugün olan ilan → hâlâ görünür (gün sonuna kadar); `test_bugun_biten_gorunur` (Task 7, JS mantığı `docs/app.js` içinde saf fonksiyon, node ile test).
5. Türkçe büyük/küçük harf aramada (İ/ı, "izmir" → "İZMİR") → eşleşir; `test_turkce_arama` (Task 7).

---

### Task 1: Proje iskeleti, ortak model, gerçek sayfa örnekleri

**Files:**
- Create: `toplayici/__init__.py`, `toplayici/model.py`, `toplayici/tarih.py`(Task 2'de dolacak), `requirements.txt`, `.gitignore`, `tests/fixtures/` (gerçek HTML/JSON örnekleri), `tests/test_model.py`

**Interfaces:**
- Produces:
  - `@dataclass Ilan(kaynak: str, kaynak_id: str, kurum: str, baslik: str, link: str, sehir: str | None = None, baslangic: date | None = None, bitis: date | None = None, tarih_ham: str = "", adet: int | None = None, kategori_ham: str = "")`
  - `Ilan.anahtar -> str` = `f"{kaynak}:{kaynak_id}"`
  - `Ilan.to_dict() -> dict` (tarihler ISO string veya None)
  - `Ilan.from_dict(d: dict) -> Ilan`
  - Kaynak adları sabitleri: `KAMUILAN="kamuilan"`, `KARIYER="kariyerkapisi"`, `ISKUR="iskur"`, `ILANGOV="ilangov"`

- [ ] **Step 1:** `git init`, `requirements.txt` (requests, beautifulsoup4, pytest), `pip install -r requirements.txt`.
- [ ] **Step 2:** Gerçek örnekleri kaydet (tarayıcı ya da requests ile): `tests/fixtures/kamuilan_liste.html` (https://kamuilan.sbb.gov.tr/), `kariyer_liste.html` (https://kariyerkapisi.gov.tr/isealim), `iskur_kamu_sayfa1.html` (Kamu filtreli arama sonucu), `ilangov_ads.json` (AdsByFilter yanıtı, ats=5). Örneklerin içinde en az 3 ilanın kurum/başlık/tarih/link'ini elle not al (`tests/fixtures/BEKLENEN.md`); parser testleri bu değerleri kullanır.
- [ ] **Step 3:** `test_model.py`: `to_dict`/`from_dict` gidiş-dönüşü eşit; `anahtar == "kamuilan:abc"`.
- [ ] **Step 4:** Model'i yaz, `pytest -q` → PASS.
- [ ] **Step 5:** Commit `feat: proje iskeleti ve ilan modeli`.

### Task 2: Tarih okuma

**Files:** Create `toplayici/tarih.py`, `tests/test_tarih.py`

**Interfaces:**
- Produces:
  - `tr_tarih(metin: str, bugun: date) -> date | None` — "09.12.2026", "9 Aralık 2026", "09 Aralık 2026 Çarşamba", "23 Aralık" (yılsız) biçimlerini okur; okuyamazsa None.
  - `tr_aralik(metin: str, bugun: date) -> tuple[date | None, date | None]` — "9 Aralık - 23 Aralık" gibi.
- Yılsız kural: yıl = bugünün yılı; bu tarih bugünden 60 günden fazla gerideyse yıl +1. Aralıkta bitiş < başlangıç ise bitiş yılı +1.

- [ ] **Step 1: Testler:**
  - `tr_tarih("09.12.2026", d(2026,12,9)) == d(2026,12,9)`
  - `tr_tarih("09 Aralık 2026 Çarşamba", ...) == d(2026,12,9)`
  - `tr_aralik("9 Aralık - 23 Aralık", d(2026,12,9)) == (d(2026,12,9), d(2026,12,23))`
  - `test_yil_gecisi`: `tr_aralik("25 Aralık - 11 Ocak", d(2026,12,9)) == (d(2026,12,25), d(2027,1,11))`; `tr_aralik("13 Ocak - 20 Ocak", d(2026,12,9)) == (d(2027,1,13), d(2027,1,20))`; `tr_aralik("25 Kasım - 14 Aralık", d(2026,12,9)) == (d(2026,11,25), d(2026,12,14))`
  - `tr_tarih("belirtilmemiş", ...) is None`; `tr_tarih("31 Şubat 2027", ...) is None`
- [ ] **Step 2:** Çalıştır → FAIL. **Step 3:** Uygula (ay adları tablosu, Türkçe küçük harfe çevirerek). **Step 4:** PASS. **Step 5:** Commit.
### Task 3: kamuilan ve Kariyer Kapısı okuyucuları

**Files:** Create `toplayici/kaynaklar/__init__.py`, `toplayici/kaynaklar/kamuilan.py`, `toplayici/kaynaklar/kariyer.py`, `toplayici/http.py`, `tests/test_kamuilan.py`, `tests/test_kariyer.py`

**Interfaces:**
- Consumes: `Ilan`, `tr_tarih`, `tr_aralik`
- Produces:
  - `toplayici/http.py`: `oturum() -> requests.Session` (Global UA), `getir(s, url, **kw) -> requests.Response` (1 sn bekleme, 30 sn zaman aşımı, 2 deneme, `raise_for_status`).
  - Her kaynak modülünde: `parse(icerik: str, bugun: date) -> list[Ilan]` ve `topla(s: requests.Session, bugun: date) -> list[Ilan]`.
- kamuilan: kart başına kurum (büyük harf başlık), başlık ("10 SÖZLEŞMELİ PERSONEL ALACAK"), aralık metni, link = `urljoin("https://kamuilan.sbb.gov.tr/", href)` (`ilanDetay.aspx?kod=...`), `kaynak_id` = `kod` parametresi, `adet` = başlığın başındaki sayı (varsa). Manşet ve liste aynı ilanı iki kez içeriyorsa `kaynak_id` ile tekilleştir.
- Kariyer Kapısı: kurum, başlık, bitiş tarihi ("09 Aralık 2026"), link = `urljoin("https://kariyerkapisi.gov.tr/", "IlanDetay?i=<guid>")`, `kaynak_id` = guid. Sayfalama varsa izle (sınır 30).

- [ ] **Step 1:** Testler (fixture'dan): ilan sayısı `BEKLENEN.md`'deki sayıya eşit; `BEKLENEN.md`'deki 3 ilanın kurum/başlık/bitis/link'i birebir; tüm linkler `https://` ile başlar ve kaynak alan adında; `kaynak_id`'ler tekil.
- [ ] **Step 2:** FAIL. **Step 3:** Uygula (BeautifulSoup). **Step 4:** PASS.
- [ ] **Step 5:** Canlı duman testi: `python -c "from toplayici.kaynaklar import kamuilan, kariyer; ..."` → her biri > 0 ilan, ilk 3 ilanı yazdır, tarayıcıda link açıp başlığın eşleştiğini gözle kontrol et.
- [ ] **Step 6:** Commit.

### Task 4: İŞKUR ve ilan.gov.tr okuyucuları

**Files:** Create `toplayici/kaynaklar/iskur.py`, `toplayici/kaynaklar/ilangov.py`, `tests/test_iskur.py`, `tests/test_ilangov.py`

**Interfaces:** Task 3 ile aynı `parse`/`topla` imzaları.
- İŞKUR: ASP.NET WebForms. `topla` önce `AcikIsIlanAra.aspx` GET, `__VIEWSTATE`/`__EVENTVALIDATION` vb. gizli alanları alır, Kamu radyo + Ara butonu ile POST, sayfaları "Sonraki Sayfa" postback'iyle gezer. Alanlar: meslek (başlık), işveren (kurum), çalışma yeri (şehir), adet, son başvuru (`dd.mm.yyyy`), ilan no (`kaynak_id`), link = sonuç satırındaki detay bağlantısı (mutlak). Satırda detay linki yoksa ilan atılır (Global Constraint). `kategori_ham` = "Kamu / Daimi / Tam Zamanlı".
- ilan.gov.tr: `POST https://www.ilan.gov.tr/api/api/services/app/Ad/AdsByFilter`, ats=5. İstek gövdesi ve başlıkları, sitenin kendi isteğinden birebir kopyalanır (tarayıcı ağ kaydından). `link = "https://www.ilan.gov.tr" + urlStr`, `kaynak_id = adNo`, `kategori_ham = values[Kategori]`, bitis = adTypeFilters'taki "Son başvuru Tarihi" (yoksa None), `adet` = "Eleman Sayısı". 403 alınırsa `KaynakEngellendi` istisnası fırlatılır (Task 6 bunu hata olarak kaydeder).

- [ ] **Step 1:** Fixture testleri (Task 3 ile aynı kalıp) + `test_ilangov_son_basvuru_yoksa_none`.
- [ ] **Step 2:** FAIL. **Step 3:** Uygula. **Step 4:** PASS.
- [ ] **Step 5:** Canlı duman testi (Task 3 Step 5 gibi). ilan.gov.tr 403 verirse bunu kaydet; kaynak sayfada "şu an okunamıyor" görünecek, plan buna göre devam eder.
- [ ] **Step 6:** Commit.

### Task 5: Tür sınıflandırma ve tekrar birleştirme

**Files:** Create `toplayici/tur.py`, `toplayici/birlestir.py`, `tests/test_tur.py`, `tests/test_birlestir.py`

**Interfaces:**
- Produces:
  - `tur_bul(ilan: Ilan) -> str` → `"akademik" | "isci" | "sozlesmeli" | "memur" | "diger"`. Sıra: kaynak iskur veya başlıkta "İŞÇİ" → isci; başlık/kategori "öğretim üyesi|öğretim elemanı|araştırma görevlisi|akademik" → akademik; "sözleşmeli|4/b" → sozlesmeli; "memur|uzman yardımcısı|müfettiş yardımcısı|kadro|kpss" → memur; aksi diger.
  - `birlestir(ilanlar: list[Ilan]) -> list[dict]` → her öğe: `Ilan.to_dict()` + `tur`, `kaynaklar: [{"kaynak","link"}]`, `id` (ilk kaynağın anahtarı).
- Birleştirme kuralı: iki ilan ancak (a) `normal(kurum)` aynı, (b) ikisinde de `bitis` var ve aynı, (c) unvan benzerliği ≥ 0.6 ise birleşir. `normal` = Türkçe büyük harf, noktalama ve "T.C.", "REKTÖRLÜĞÜ", "BAŞKANLIĞI", "GENEL MÜDÜRLÜĞÜ" gibi ekler atılmış. Unvan benzerliği = başlıklardaki anlamlı kelimelerin (sayılar, "ALIM", "İLANI", "ALACAK", "PERSONEL" hariç) Jaccard oranı. Birleşik kayıtta alanlar ilk dolu değerden; kaynak sırası: kariyerkapisi, kamuilan, ilangov, iskur.

- [ ] **Step 1: Testler:** `test_ayni_ilan_uc_kaynakta_birlesir` (TCDD müfettiş yardımcısı, üç kaynak, aynı bitiş → 1 kayıt, 3 link); `test_ayni_kurum_farkli_unvan_birlesmez` (Gelir İdaresi hizmetli/şoför/tekniker aynı bitiş → 3 kayıt); `test_bitis_yoksa_birlesmez`; `tur_bul` için her türden bir örnek.
- [ ] **Step 2:** FAIL. **Step 3:** Uygula. **Step 4:** PASS. **Step 5:** Commit.

### Task 6: Çalıştırıcı (toplama + veri dosyası + git push)

**Files:** Create `toplayici/calistir.py`, `tests/test_calistir.py`

**Interfaces:**
- Consumes: tüm `topla`, `birlestir`
- Produces: `docs/data/ilanlar.json` şeması:
  ```json
  {"guncelleme": "2026-12-09T14:00:00+03:00",
   "kaynak_durum": {"kamuilan": {"ok": true, "son_basari": "...", "adet": 170, "hata": null}, ...},
   "ilanlar": [ {...birlestir çıktısı..., "ilk_gorulme": "2026-12-09T14:00:00+03:00"} ]}
  ```
- `calistir(bugun: date, simdi: datetime, kaynaklar: dict[str, Callable], onceki: dict | None) -> dict` (saf, test edilir); `main()` dosyayı okur/yazar, `git add docs/data && git commit && git push` (değişiklik yoksa commit atlanır).
- Kurallar: bir kaynak istisna fırlatırsa veya 0 ilan dönerse → `ok=false`, `hata` dolu, o kaynağın önceki ham ilanları kullanılır (`onceki["ham"][kaynak]` — JSON'da ayrıca `ham` bölümü saklanır). `ilk_gorulme` önceki veride aynı `id` varsa korunur. Bitişi 30 günden eski ilanlar dosyadan atılır.
- Günlük: `kayit/toplayici.log` (gitignore), her çalıştırmada kaynak başına adet/hata.

- [ ] **Step 1: Testler:** `test_bos_sonuc_hata_sayilir` (bir kaynak [] döner → ok false, önceki ilanları duruyor); `test_istisna_digerlerini_durdurmaz`; `test_ilk_gorulme_korunur`; `test_eski_ilan_atilir`.
- [ ] **Step 2:** FAIL. **Step 3:** Uygula. **Step 4:** PASS.
- [ ] **Step 5:** Canlı çalıştır (push'suz: `--yerel`), JSON'u incele. **Step 6:** Commit.

### Task 7: Sayfa

**Files:** Create `docs/index.html`, `docs/app.js`, `docs/style.css`, `tests/test_app.mjs`

**Interfaces:**
- Consumes: `docs/data/ilanlar.json`
- `app.js` saf fonksiyonları (export, node ile test): `trKucuk(s) -> string` (`toLocaleLowerCase("tr")`), `filtrele(ilanlar, {q, sehir, kurum, turler:Set, kaynak, bugun}) -> ilanlar`, `yeniMi(ilan, simdi) -> bool` (ilk_gorulme ≤ 24 saat), `kalanGun(ilan, bugun) -> number|null`.
- Görünüm: üstte başlık, son güncelleme ve her kaynağın durumu (okunamayan kaynak kırmızı uyarı), Global Constraint'teki resmi-değil notu; arama kutusu; şehir/kurum/tür/kaynak seçimleri (tür onay kutuları; akademik kapalı başlar); liste kartları: kurum, başlık, şehir, adet, "Son başvuru: 23 Aralık 2026 (14 gün kaldı)" veya "Tarihi kaynakta kontrol et", "YENİ" etiketi, her kaynak için "kamuilan'da aç" gibi buton. Sıralama: bitişe göre artan, tarihsizler sonda. Telefon genişliğinde tek sütun. Filtreler URL'ye (`?q=&sehir=`) yazılır ki akrabaya filtreli link atılabilsin.

- [ ] **Step 1: Testler** (`node --test tests/test_app.mjs`): `test_turkce_arama` (q "izmir" → sehir "İZMİR" eşleşir; q "ISPARTA" ↔ "Isparta"); `test_bugun_biten_gorunur`; `test_suresi_gecen_gizli`; `test_akademik_varsayilan_gizli`.
- [ ] **Step 2:** FAIL. **Step 3:** Uygula. **Step 4:** PASS.
- [ ] **Step 5:** Yerel sunucu (`python -m http.server -d docs`) ile tarayıcıda aç, masaüstü ve 375px genişlikte ekran görüntüsü al, filtreleri dene. **Step 6:** Commit.

### Task 8: GitHub yayını ve saatlik görev

**Files:** Create `zamanlayici/kur.ps1`, `zamanlayici/calistir.cmd`, `README.md`

- [ ] **Step 1:** `gh repo create memur-ilanlari --public --source . --push`; Pages'i `main` dalı `/docs` klasöründen aç (`gh api -X POST repos/{owner}/memur-ilanlari/pages -f "source[branch]=main" -f "source[path]=/docs"`).
- [ ] **Step 2:** `calistir.cmd`: proje klasörüne geç, `python -m toplayici.calistir`. `kur.ps1`: `Register-ScheduledTask` adı "Memur Ilan Paneli", saatte bir tekrar, kullanıcı oturumunda, pil ile de çalış, kaçırılanı başlangıçta çalıştır (`StartWhenAvailable`).
- [ ] **Step 3:** Görevi elle tetikle (`Start-ScheduledTask`), log'da kaynak adetlerini, GitHub'da yeni commit'i, Pages adresinde güncel saati doğrula.
- [ ] **Step 4:** README: ne yapar, görev nasıl durdurulur/kaldırılır, log nerede. Commit + push.

### Task 9: Doğruluk denetimi

- [ ] **Step 1:** `toplayici/denetle.py`: yayınlanan JSON'dan her kaynaktan rastgele 5 ilan seç, linki GET et, 200 dönüyor ve sayfa metninde kurum adının ilk kelimesi geçiyor mu bak; tarih varsa sayfa metninde gün ve ay geçiyor mu bak. Sonucu yazdır.
- [ ] **Step 2:** Çalıştır; uyuşmazlık varsa ilgili okuyucuyu düzelt (fixture + test ekleyerek), tekrar çalıştır → tüm örnekler tutarlı.
- [ ] **Step 3:** Birleştirilmiş ilanlardan 5'ini elle aç, gerçekten aynı ilan olduklarını kontrol et. Commit.
