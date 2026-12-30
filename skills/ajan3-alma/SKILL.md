---
name: ajan3-alma
description: Ajan 2'den gelen tedarik tahsis planını şema ve izlenebilirlik (kaynak, üretim zamanı) açısından doğrular; eksiklik veya tutarsızlık varsa gerekçeli red zarfı döndürür.
---

# ajan3-alma — Ajan 2 Çıktısını Alma ve Şema Doğrulama

## Ne yapar
Ajan 3 (Risk Denetimi ve Nihai Yönetici Raporlama) hattının **1. aşamasıdır**. `src/ajan3_denetim.py` içindeki `plan_girdisini_dogrula()` fonksiyonu aracılığıyla Ajan 2'nin ürettiği JSON zarfını okur; mesaj durumunu, özet nesnesini ve her sipariş satırının izlenebilirlik alanlarını (`kaynak`, `uretim_zamani`) denetler. Eksik veya geçersiz alan bulunursa işlemi durdurur ve gerekçeli **red zarfı** (`durum: "red"`, `hedef_ajan: "ajan2"`) döndürür.

## Kullandığı dosyalar
| Dosya | Rol |
|---|---|
| `runs/<oturum-id>/ajan2.json` (`--girdi` ile verilir, zorunlu) | Girdi: Ajan 2 tedarik tahsis planı |
| `docs/mesaj-bicimi.md` | Referans: ajanlar arası mesaj ve geri gönderme şeması |
| `src/ajan3_denetim.py` | Doğrulama motoru (`plan_girdisini_dogrula`, `red_zarfi_olustur`) |
| `data/ajan3_red_cikti.json` | Çıktı (hatalı girdi durumunda): gerekçeli red zarfı JSON |

## Doğrulama kuralları
1. **Kök JSON nesnesi:** Girdi geçerli bir JSON nesnesi (`dict`) olmalıdır.
2. **Zarf kimliği ve durumu:**
   - `mesaj_id` boş olmamalıdır.
   - `durum` alanı `"onay"` (veya `docs/mesaj-bicimi.md` uyumlu `"kabul"`) olmalıdır; `"red"` veya tanımsız durumlar kabul edilmez.
3. **Özet izlenebilirliği (`icerik.ozet`):**
   - `icerik` bir nesne olmalıdır.
   - `icerik.ozet` nesnesinde hem `kaynak` hem de `uretim_zamani` (ISO 8601) alanları dolu olmalıdır.
4. **Plan satırları (`icerik.tedarik_plani`):**
   - `tedarik_plani` en az 1 satır içeren bir liste olmalıdır.
   - Her satırda boş olmayan `kaynak` (kaynak dosya/URL referansı) ve `uretim_zamani` (ISO 8601 zaman damgası) bulunmalıdır.

## Gerekçeli red zarfı biçimi
Herhangi bir kural ihlalinde Ajan 3 işleme aşamasına geçmez ve şu yapıda red zarfı üretir:
- `mesaj_id`: `red-a3-<YYYYMMDDHHMMSS>`
- `referans_mesaj_id`: Gelen mesajın `mesaj_id` değeri (yoksa `"bilinmiyor"`)
- `gonderen`: `"ajan3"`
- `durum`: `"red"`
- `hedef_ajan`: `"ajan2"`
- `gerekce`: `"Ajan 2 planında şema veya izlenebilirlik eksikliği tespit edildi."`
- `sorunlu_alanlar`: Hatalı her alan için `alan`, `beklenen`, `gelen` (ve varsa `siparis_id`) listesi
- `uretim_zamani`: ISO 8601 yerel zaman damgası
- `kaynak`: Girdi dosyasının göreli yolu

## Nasıl çalıştırılır
Repo kök dizininden:

```bash
python src/ajan3_denetim.py --girdi runs/<oturum-id>/ajan2.json --cikti tests/fixtures/ajan3_onay_cikti.json
```

Hatalı girdi testinde `--girdi` olarak bozuk/eksik bir JSON verilir; çıktı dosyasına red zarfı yazılır ve terminalde `[AJAN 3 RED]` özeti gösterilir.

## Adım adım talimat
1. Ajan 2 çıktısının (`--girdi`) varlığını ve UTF-8 JSON olarak okunabildiğini doğrula.
2. `plan_girdisini_dogrula()` kontrolünü çalıştır.
3. `sorunlar` listesi boş değilse `red_zarfi_olustur()` ile gerekçeli red zarfını yaz ve işlemi `ajan3-isleme` aşamasına geçirmeden sonlandır.
4. Tüm kontroller geçerse veriyi `skills/ajan3-isleme/SKILL.md` aşamasına devret.

