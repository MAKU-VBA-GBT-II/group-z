---
name: ajan1-alma
description: Ajan 1 açık web kaynaklarından (TCMB, Trading Economics, Denizcilik GM) piyasa verisini robots.txt kuralına uyarak, bekleme, zaman aşımı ve yeniden denemeyle toplar; kaynak başarısızsa anlamlı hata bildirir.
---

# ajan1-alma: Web Kaynaklarından Veri Alma

## Ne yapar
Ajan 1 (Web Verisi Toplama) hattının 1. aşamasıdır. `src/ajan1_topla.py` üç açık kaynaktan ham piyasa verisini çeker. Hiçbir kaynakta oturum açılmaz, yalnızca herkese açık sayfalar okunur.

## Kaynaklar
| `icerik` anahtarı | Kaynak | Adres | Yöntem | Fonksiyon |
|---|---|---|---|---|
| `kurlar` | TCMB | `https://www.tcmb.gov.tr/kurlar/today.xml` | XML (requests) | `tcmb_kurlari_cek()` |
| `emtialar` | Trading Economics | `https://tradingeconomics.com/commodities` | Playwright (headless) | `trading_economics_emtia_cek()` |
| `liman_duyurulari` | T.C. Denizcilik GM | `https://denizcilik.uab.gov.tr/duyurular` | HTML (requests + BeautifulSoup) | `denizcilik_duyurulari_cek()` |

## Alma kuralları
1. **robots.txt:** Her kaynaktan önce `robots_izinli_mi()` çalışır. İzin yoksa `PermissionError` ile durulur ve kaynak atlanmaz, hata olarak raporlanır. robots.txt okunamazsa (ağ hatası, zaman aşımı, 404 dahil HTTP 200 dışı yanıt) izin doğrulanamadığı için veri çekilmez (fail-closed).
2. **Nazik hız:** Her kaynak öncesi bekleme vardır (TCMB 2 sn, Denizcilik GM 3 sn); kaynaklar sırayla, art arda yüklemeden çekilir.
3. **Zaman aşımı:** Sayfa istekleri 15-20 sn ile sınırlıdır.
4. **Yeniden deneme:** En fazla 2 deneme (`DENEME_SAYISI`), denemeler arası 3 sn. Yalnızca geçici hatalar yeniden denenir: zaman aşımı, bağlantı hatası, HTTP 429/500/502/503/504. XML ayrıştırma hatası ve robots engeli yeniden denenmez.
5. **Toplam süre sınırı:** Çekirdek 180 sn'de keser; Ajan 1 bu yüzden 150 sn (`--sure-siniri`) sonra yeni kaynağa başlamaz ya da yeniden denemez.
6. **Boş sonuç hata sayılır:** Boş liste ya da okunabilir duyuru metni bulunamayan sayfa "her şey normal" diye yorumlanmaz, hata olarak bildirilir.
7. **Gizli bilgi:** Ekrana ve loga yazılan her hata metni `temizle()` ile yerel yol, token ve Bearer bilgisinden arındırılır.

## Hata bildirimi
Her hata `KaynakHatasi` ile "kaynak: neden" biçiminde, okunur bir nedenle bildirilir (ör. "istek zaman aşımına uğradı", "sunucu HTTP 503 döndürdü", "robots.txt engeli"). Program çökmez.

## Nasıl çalıştırılır
Repo kök dizininden:
```
python src/ajan1_topla.py --oturum-id oturum-01
```
Trading Economics için Playwright tarayıcısı kurulu olmalıdır (`requirements.txt` ve README'deki kurulum adımları).

## Adımlar
1. İnternet bağlantısını ve Playwright kurulumunu kontrol et.
2. Komutu çalıştır; her kaynak sırayla çekilir.
3. Başarısız kaynak varsa hata satırındaki nedeni oku.
4. Toplanan ham veriyi `ajan1-isleme` aşamasına devret.

## Bilinen sınır
Kaynak sitelerin sayfa yapısı değişirse ayrıştırma bozulabilir; bu durumda ilgili kaynak "boş sonuç" hatası verir ve sessizce eski ya da uydurma veri üretilmez.
