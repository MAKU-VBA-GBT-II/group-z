---
name: ajan3-teslim
description: Risk denetimi sonucuna göre şema/hesap hatasında red zarfı, eşik aşımında onay + uyarı zarfı, ihlal yoksa onay JSON ve yönetici Markdown raporu üretir; rapordaki her sayı için kaynak ve zaman damgası yazar.
---

# ajan3-teslim — Red Zarfı veya Onay JSON + Markdown Rapor Teslimi

## Ne yapar
Ajan 3 hattının **3. (son) aşamasıdır**. `skills/ajan3-isleme/SKILL.md` sonucuna göre iki daldan birini üretir:
<<<<<<< HEAD
- **İhlal veya şema hatası varsa:** `hedef_ajan: "ajan2"` adresli, somut gerekçeli ve `sorunlu_alanlar` listeli **onay + uyarı zarfını** JSON olarak kaydeder; onay Markdown raporu üretmez.
- **İhlal yoksa:** `alici: "cekirdek"`, `durum: "onay"` zarfını JSON olarak yazar ve yönetici **Markdown raporunu** (`reports/ajan3_onay_raporu.md`) oluşturur. JSON çıktısında ve Markdown raporundaki her sayısal göstergenin yanında **kaynak** ve **zaman damgası** bulunur.
=======
- **İhlal veya şema hatası varsa:** `hedef_ajan: "ajan2"` adresli, somut gerekçeli ve `sorunlu_alanlar` listeli **red zarfını** JSON olarak kaydeder; onay Markdown raporu üretmez.
- **İhlal yoksa:** `alici: "cekirdek"`, `durum: "onay"` zarfını JSON olarak yazar ve yönetici **Markdown raporunu** (`tests/fixtures/ajan3_onay_raporu.md`) oluşturur. JSON çıktısında ve Markdown raporundaki her sayısal göstergenin yanında **kaynak** ve **zaman damgası** bulunur.
>>>>>>> origin/main

## Kullandığı dosyalar
| Dosya | Rol |
|---|---|
| `src/ajan3_denetim.py` | Teslim fonksiyonları (`calistir`, `red_zarfi_olustur`, `markdown_raporu_olustur`) |
<<<<<<< HEAD
| `data/ajan3_onay_cikti.json` | Çıktı (onay): Denetim onay JSON zarfı |
| `reports/ajan3_onay_raporu.md` | Çıktı (onay): Kaynak ve zaman damgalı yönetici raporu |
| `data/ajan3_onay_cikti.json` | Çıktı (red): Gerekçeli onay + uyarı zarfı JSON dosyası |
=======
| `tests/fixtures/ajan3_onay_cikti.json` | Çıktı (onay): Denetim onay JSON zarfı |
| `tests/fixtures/ajan3_onay_raporu.md` | Çıktı (onay): Kaynak ve zaman damgalı yönetici raporu |
| `data/ajan3_red_cikti.json` | Çıktı (red): Gerekçeli red zarfı JSON dosyası |
>>>>>>> origin/main

## İzlenebilirlik ve çıktı kuralları
1. **Red zarfı (`durum: "red"`):**
   - `mesaj_id`, `referans_mesaj_id`, `gonderen` (`"ajan3"`), `durum` (`"red"`), `hedef_ajan` (`"ajan2"`), `gerekce`, `sorunlu_alanlar` (`siparis_id`, `alan`, `beklenen`, `gelen`), `uretim_zamani` ve `kaynak` alanlarını içerir.
   - Red durumunda `--rapor` dosyası oluşturulmaz.
2. **Onay JSON (`durum: "onay"`):**
   - `mesaj_id`, `referans_mesaj_id`, `gonderen` (`"ajan3"`), `alici` (`"cekirdek"`), `asama` (`"teslim"`), `durum` (`"onay"`), `uretim_zamani`, `kaynak`, `denetim_kurallari` ve `sonuc` bölümlerini içerir.
3. **Yönetici Markdown Raporu (`tests/fixtures/ajan3_onay_raporu.md`):**
   - Üst bilgi bölümünde `Rapor Kimliği`, `Referans Plan`, `Denetim Durumu`, `Üretim Zamanı` ve `Veri Kaynağı` yer alır.
   - **1. Maliyet ve Kur Maruziyeti Özeti**, **2. Emtia Bazlı Harcama Dağılımı** ve **3. Önerilen Tedarikçi Tahsis Dağılımı** tablolarındaki her sayısal değer satırında `Kaynak` ve `Zaman` sütunları açıkça belirtilir.
   - **4. Yönetici Tavsiyesi** bölümündeki değerlendirmeler de kaynak ve zaman referansı taşır.

## Nasıl çalıştırılır
Onay senaryosu:

```bash
python src/ajan3_denetim.py --girdi runs/<oturum-id>/ajan2.json --cikti tests/fixtures/ajan3_onay_cikti.json --rapor tests/fixtures/ajan3_onay_raporu.md
```

Gerekçeli red senaryosu:

```bash
python src/ajan3_denetim.py --girdi tests/fixtures/ajan3_girdi_red.json --cikti data/ajan3_red_cikti.json
```

## Adım adım talimat
1. Denetim sonucunda ihlal veya risk eşiği aşımı varsa `--cikti` dosyasına onay + uyarı zarfını yaz ve gerekçeyi özetle.
2. `durum == "onay"` döndüyse hem `--cikti` JSON dosyasını hem `--rapor` Markdown dosyasını yaz.
3. Rapor dosyasındaki tüm sayısal tablolarda `Kaynak` ve `Zaman` sütunlarının dolu olduğunu doğrula.
4. Kısa test betiğini (`python tests/test_ajan3.py`) çalıştırarak tüm aşamaların geçtiğini doğrula ve ilgili Issue'ya (`#36`) kanıt yorumu ekle.

<<<<<<< HEAD

> Not (#107): Risk eşiği aşımları red yerine onay + uyarı olarak raporlanır.


=======
>>>>>>> origin/main
