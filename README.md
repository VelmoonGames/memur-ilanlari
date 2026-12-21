# Kamu Personel İlanları

Kariyer Kapısı, kamuilan.sbb.gov.tr ve İŞKUR (kamu) ilanlarını tek sayfada toplar.
Bu bilgisayardaki saatlik görev ilanları çeker, `docs/data/ilanlar.json` dosyasını günceller ve
GitHub'a gönderir. Sayfa GitHub Pages'te yayınlanır.

**Bu sayfa resmi değildir.** Başvurmadan önce ilanın asıl sayfası okunmalıdır.

## Günlük kullanım

Bir şey yapmana gerek yok. Bilgisayar açıkken saatte bir kendiliğinden güncellenir. Kapalıyken
liste son hâlinde kalır; sayfanın üstünde "son güncelleme" saati görünür.

- Hemen güncellemek için: `zamanlayici\simdi-calistir.cmd` dosyasına çift tıkla.
- Görevi kurmak / yeniden kurmak: `powershell -ExecutionPolicy Bypass -File zamanlayici\kur.ps1`
- Görevi kaldırmak: `powershell -ExecutionPolicy Bypass -File zamanlayici\kaldir.ps1`
- Ne olduğunu görmek: `kayit\toplayici.log`

## Kaynaklar ve bilinen sınırlar

| Kaynak | Nasıl okunur | Not |
|---|---|---|
| Kariyer Kapısı | Sayfanın kendi kullandığı herkese açık veri | Linkler doğrudan ilana gider |
| kamuilan.sbb.gov.tr | Ana sayfa | Site ilan linklerini oturuma bağlıyor; link ana sayfaya gider |
| İŞKUR | "Kamu" araması | Ayrıntı/başvuru İŞKUR girişi ister. Engelli / eski hükümlü ilanları işaretli |
| ÖSYM | Ana sayfadaki KPSS tercih duyurusu ve PDF tabloları | Yalnız tercih döneminde dolar; AİS'e girilmez |
| ilan.gov.tr | — | Dahil değil: site otomatik erişimi engelliyor |

Bir site o saat okunamazsa o sitenin son iyi verisi korunur ve sayfada uyarı çıkar.
Aynı ilan birden fazla sitedeyse yalnız kurum, bitiş tarihi ve unvan birebir tutuyorsa birleştirilir.

## Geliştirme

```
pip install -r requirements.txt
python -m pytest -q
node --test tests/test_app.mjs
python -m toplayici.calistir --yerel   # GitHub'a göndermeden dene
python -m http.server -d docs          # sayfayı yerelde aç
```

## Şart filtreleri (öğrenim, KPSS, belge)

`toplayici/ayrinti.py` her ilanın ayrıntı sayfasını/PDF'ini bir kez okuyup `kayit/ayrinti.json`
içinde saklar (48 saatte bir tazeler); `toplayici/sartlar.py` metinden şartları çıkarır. Emin
olunamayan şart boş kalır ve sayfa o ilanı gizlemez. İŞKUR'da öğrenim ayrı bir alandır, diğer
kaynaklarda metinden okunur ("İlanda geçen öğrenim").

## KPSS tercih kadroları (ÖSYM)

`toplayici/kaynaklar/osym.py` osym.gov.tr ana sayfasında açık bir KPSS tercihi bulursa kadro
tablolarını, nitelik kodlarını ve bölüm listelerini okuyup `docs/data/osym.json` dosyasına yazar.
Belgeler değişmedikçe yeniden indirilmez. Tek bir satır beklenen kalıba uymazsa hiçbir şey
değiştirilmez, sayfada uyarı çıkar. Bölüm filtresi ÖSYM'nin kendi program kodlarını kullanır.
`python -m toplayici.denetle` yayındaki her kadroyu PDF'in düz metniyle karşılaştırır.

## Kaydetme ve hatırlama

`docs/kayit.js` kaydedilen ilanları/kadroları ve son girilen öğrenim, puan, şehir, bölüm ve
cinsiyet bilgisini yalnız o cihazın tarayıcısında (`localStorage`, anahtar `memur-panel`) tutar.
Bağlantıyla gelen filtreler hatırlanan bilginin yerine geçer; "Unut" ya da "Filtreleri temizle" bilgiyi siler.

## Önceki taban puanlar

`docs/data/taban.json` önceki tercih dönemlerinin en küçük puanlarını tutar; saatlik görev bu dosyaya dokunmaz.
Yeni bir dönemin puanları yayımlanınca `toplayici/taban.py` içindeki `DONEMLER` listesine iki sayfanın adresi
eklenir ve `python -m toplayici.taban` çalıştırılır. Kod, kurum, il, unvan ve kontenjan iki belgede aynı
değilse dosya yazılmaz. Sayfada yalnız düzeyi, unvanı, öğrenim kodları ve cinsiyet şartı aynı kadrolar gösterilir.

## Telefona bildirim (ntfy)

Kişi eklemek için `zamanlayici\bildirim-ekle.cmd` dosyasına çift tıkla: adı ve sitede filtreleri seçince adres
çubuğunda oluşan bağlantıyı ister, telefona yazılacak kanal adını verir. Kişiler git'e girmeyen
`kayit/bildirim.json` içinde durur; ntfy.sh'e ad, puan ya da filtre gönderilmez. 23.00-08.00 arası gönderilmez.
Görmek: `python -m toplayici.bildirim liste`, silmek: `python -m toplayici.bildirim sil "Ad"`.
