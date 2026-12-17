---
name: ajan1-isleme
description: Ham web verisini kur, emtia ve liman kayıtlarına dönüştürür; her kayda kaynak, tarih ve üretim zamanı ekler, vekil kaynakları işaretler, liman aksama risk katsayısını hesaplar.
---

# ajan1-isleme: Ham Veriyi Düzenli Kayıtlara Çevirme

## Ne yapar
Ajan 1 hattının 2. aşamasıdır. `ajan1-alma`'nın çektiği ham veriyi Ajan 2'nin okuyacağı üç kayıt listesine dönüştürür: `kurlar`, `emtialar`, `liman_duyurulari`. Hepsi `src/ajan1_topla.py` içindedir.

## Dönüştürme kuralları

### Kurlar (`kurlar`)
- Yalnızca **USD** ve **EUR** alınır. Alış ya da satış değeri boş olan kur atlanır.
- Değerler 4 basamağa yuvarlanır. Tarih TCMB XML'deki `Date` alanından ISO biçimine çevrilir; okunamazsa bugünün tarihi kullanılır.
- USD/EUR kurlarından ikisi de ayrıştırılamazsa hata verilir.
- Alanlar: `para_birimi`, `alis`, `satis`, `tarih`, `kaynak`, `uretim_zamani`.

### Emtialar (`emtialar`)
- Hedef emtialar: Alüminyum, Bakır, Çelik, Plastik / Polietilen, Ham Petrol / Nafta (`HEDEF_EMTIALAR`).
- Ham tablo satırı, ad anahtarlarıyla `en_iyi_satir()` üzerinden eşlenir. **Aynı satır iki emtiaya sessizce yazılmaz.**
- Birincil satır tabloda yoksa tanımlı **vekil** satır kullanılır (ör. Plastik için `crude oil`) ve kayda `vekil_kaynak: true` ile açıklayıcı `not` eklenir.
- Alanlar: `emtia_adi`, `kaynak_emtia_kodu`, `birim_fiyat_usd`, `birim`, `gunluk_degisim_yuzde` (2 basamak), `tarih`, `kaynak`, `uretim_zamani`.

### Liman duyuruları (`liman_duyurulari`)
- Limanlar: Ambarlı, Alsancak, Mersin, Samsunport, Derince / Kocaeli (`LIMANLAR`).
- Bir limanın adını ya da anahtar kelimesini **ve** aksama anahtar kelimesini (fırtına, kapalı, kısıt, grev, durdurul, olumsuz hava, uyarı...) birlikte içeren duyuru varsa: `durum: Aksama`, `risk_katsayisi: 1.65`, başlık ilk 140 karakter.
- Eşleşme yoksa: `durum: Normal`, `risk_katsayisi: 1.0`, başlık "Aktif liman aksama duyurusu tespit edilmedi".
- Alanlar: `liman_adi`, `durum`, `risk_katsayisi`, `baslik`, `tarih`, `kaynak`, `uretim_zamani`.

## İzlenebilirlik kuralı
Her kayıtta **kaynak** ve **uretim_zamani** bulunur. Ajan 2'nin `ajan2-alma` aşaması bunlar eksikse girdiyi reddeder.

## Dosyalar
| Dosya | Rol |
|---|---|
| `src/ajan1_topla.py` | Dönüştürme fonksiyonları (`emtia_esle`, `denizcilik_duyurulari_cek`, ...) |
| `docs/mesaj-bicimi.md` | Referans şema |

## Adımlar
1. `ajan1-alma` ham veriyi verdiyse kayıtları üret.
2. Her kayda kaynak, tarih ve üretim zamanını ekle.
3. Vekil kaynak kullanıldıysa işaretle.
4. Kayıt listesini `ajan1-teslim`'e devret.

## Bilinen sınır
Liman riski anahtar kelime eşleşmesine dayanır. Duyuru dilini anlamaz, bu yüzden yanlış pozitif ya da kaçırma olabilir. Risk katsayıları sabittir (1.0 ve 1.65), canlı bir risk modeli değildir.
