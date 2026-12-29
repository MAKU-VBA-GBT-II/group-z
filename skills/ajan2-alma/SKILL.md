---
name: ajan2-alma
description: Ajan 1 piyasa verisini şema, kaynak izlenebilirliği ve tarih tazeliği açısından doğrular; eksik alan, geçersiz kaynak veya bayat tarih varsa gerekçeli red zarfı döndürür.
---

# ajan2-alma: Ajan 1 Çıktısını Alma ve Doğrulama

## Ne yapar
Ajan 2 (Veri Birleştirme ve Tedarik Optimizasyonu) hattının 1. aşamasıdır. `src/ajan2_analiz.py` içindeki `piyasa_girdisini_dogrula()` fonksiyonu Ajan 1'in piyasa verisini (kur, emtia, liman) okur ve denetler. Kurala uymayan bir girdi işleme aşamasına geçmez, gerekçeli red zarfıyla Ajan 1'e geri gönderilir.

## Dosyalar
| Dosya | Rol |
|---|---|
| `runs/<oturum-id>/ajan1.json` (`--piyasa` ile verilir, zorunlu) | Girdi: Ajan 1 piyasa verisi |
| `docs/mesaj-bicimi.md` | Referans: mesaj ve geri gönderme şeması |
| `src/ajan2_analiz.py` | Doğrulama motoru |
| `data/ajan2_red_cikti.json` | Hatalı girdide üretilen red zarfı |

## Doğrulama kuralları
1. Kök, geçerli bir JSON nesnesi olmalıdır.
2. Dolu olması zorunlu alanlar: `mesaj_id`, `gonderen`, `alici`, `durum`, `uretim_zamani`, `icerik`.
3. `durum` değeri `onay` olmalıdır.
4. `uretim_zamani` ISO 8601 olmalı ve en fazla `--max-yas-saat` (varsayılan 72) saat eski olmalıdır; aksi hâlde bayat veri sayılır.
5. `icerik.kurlar`, `icerik.emtialar` ve `icerik.liman_duyurulari` en az 1 öğeli liste olmalıdır.
6. Her öğede boş olmayan `kaynak` ve ISO 8601 `uretim_zamani` bulunmalıdır.
7. Her kurun `satis` değeri sayı ve 0'dan büyük olmalıdır.

## Gerekçeli red zarfı
Herhangi bir kural ihlalinde şu alanlarla zarf yazılır: `mesaj_id` (`red-a2-<zaman>`), `referans_mesaj_id`, `gonderen: ajan2`, `durum: red`, `hedef_ajan: ajan1`, `gerekce` (ilk 3 sorunun özeti), `sorunlu_alanlar` (her biri için `alan`, `beklenen`, `gelen`), `uretim_zamani`, `kaynak`.

## Nasıl çalıştırılır
```
python src/ajan2_analiz.py --piyasa tests/fixtures/ajan1_bozuk.json --siparisler data/siparisler_ajan2.csv --cikti data/ajan2_red_cikti.json
```
Terminalde `[AJAN 2 RED]` ve gerekçe satırı görünür.

## Adımlar
1. Girdi dosyasının UTF-8 JSON olarak okunduğunu doğrula.
2. Kuralları sırayla uygula.
3. Sorun varsa red zarfını yaz ve `ajan2-isleme`'ye geçme.
4. Sorun yoksa veriyi `ajan2-isleme`'ye devret.

## Bilinen sınır
Sipariş CSV'si bu aşamada doğrulanmaz. `ajan2-isleme` şu sütunları bekler: `siparis_id`, `tedarikci`, `ilgili_emtia`, `teslimat_limani`, `para_birimi`, `miktar`, `birim_fiyat_tl`, `toplam_tutar_tl`, `teslimat_durumu`.