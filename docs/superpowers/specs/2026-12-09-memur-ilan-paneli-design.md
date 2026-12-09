# Memur İlan Paneli — Tasarım

Tarih: 2026-12-09 · Durum: onaylandı

## Amaç
Kamu personel alım ilanlarını dört resmi siteden tek sayfada toplamak; kullanıcı, akrabaları ve
arkadaşları için arama ve filtreyle hızlıca taranabilir olsun. Sürekli farklı siteleri gezmek bitsin.

## Hedefler
- kamuilan.sbb.gov.tr, Kariyer Kapısı (kariyerkapisi.gov.tr/isealim), İŞKUR (yalnız Kamu) ve
  ilan.gov.tr (Personel Alımı) ilanlarını toplamak.
- Saatte bir, kullanıcının bilgisayarında (açıkken) güncellemek.
- Telefonda da rahat açılan tek sayfa: arama, şehir / kurum / tür / kaynak filtresi, son başvuruya
  göre sıralama, süresi geçenler gizli, son 24 saatte eklenenlere "yeni" etiketi, en üstte son
  güncelleme saati.
- Akrabalar link ile erişir (GitHub Pages).

## Hedef olmayanlar
- Başvuru yapmak, e-Devlet girişi, bildirim/e-posta.
- Kullanıcıya göre uygunluk (bölüm, KPSS puanı) hesaplamak.

## Asla olmaması gerekenler (kullanıcının açık isteği)
- **Yanlış ilana / yanlış başvuruya yönlendirmek.** Her satırın linki, o ilanın kaynak sitedeki
  kendi sayfasına gider; link hiçbir zaman tahminle kurulmaz, kaynaktan okunur.
- **Yanlış tarih göstermek.** Tarih kaynakta okunamazsa uydurulmaz: "Tarihi kaynakta kontrol et"
  yazılır. Tarihler kaynağın verdiği haliyle de saklanır.
- **Farklı ilanları yanlışlıkla birleştirmek.** Emin olunmayan durumda birleştirilmez (iki satır
  görünmesi, yanlış birleştirmeden iyidir).
- **Eski veriyi güncelmiş gibi göstermek.** Her kaynağın son başarılı okuma saati sayfada görünür;
  bir kaynak okunamazsa o kaynağın eski ilanları korunur ve uyarı gösterilir.
- Sayfada "bu bilgiler resmi değildir, başvurmadan önce asıl ilanı okuyun" notu bulunur.

## Yaklaşımlar
1. GitHub Actions'ta bulutta toplama + GitHub Pages — bilgisayar kapalıyken de güncel; ilan.gov.tr
   yurt dışı sunucuları engelleyebilir.
2. **Seçilen:** Toplayıcı kullanıcının bilgisayarında (Windows Görev Zamanlayıcı, saatte bir), veri
   GitHub deposuna gönderilir, sayfa GitHub Pages'te. Kullanıcı bunu seçti; ev bağlantısından
   istekler daha az engellenir. Bedeli: bilgisayar kapalıyken liste güncellenmez.
3. Yalnızca yerel sayfa — akrabalar erişemediği için elendi.

## Kararlar
- Kullanıcının: bilgisayarda çalışan toplayıcı, saatlik yenileme, dört kaynak.
- Benim (Claude) kararlarım:
  - Python ile toplayıcı (bilgisayarda kurulu), tek dosyalık statik sayfa (HTML + JS), veri `data/ilanlar.json`.
  - Akademik ilanlar varsayılan gizli, tek tıkla açılır.
  - İŞKUR ilanları "işçi" türüyle etiketlenir.
  - Depo herkese açık (ücretsiz GitHub Pages koşulu); kullanıcıya söylendi.
  - Her kaynak okuyucusu gerçek sayfa örnekleriyle test edilir; bir kaynak bozulursa diğerleri çalışır.
  - Siteleri yormamak için istekler arası bekleme ve makul sayfa sınırı.

## Builder'a bırakılanlar
- Her sitenin sayfa yapısından alanları okuma ayrıntıları; ilan.gov.tr korumasına karşı tarayıcı
  benzeri istek (gerekirse kaynak kapalı kalır, sayfada belirtilir).
- Tür sınıflandırma kuralları (başlıktaki anahtar kelimelerle; emin değilse "diğer").
