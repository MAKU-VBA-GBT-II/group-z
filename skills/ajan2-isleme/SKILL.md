---
name: ajan2-isleme
description: Piyasa verisini (kur, emtia, liman) sipariş havuzuyla birleştirir, piyasa uyarlamalı birim fiyat ve tedarikçi önerisi hesaplar.
---

# ajan2-isleme: Birleştirme ve Tedarik Optimizasyonu

## Ne yapar
Doğrulanmış Ajan 1 verisini sipariş CSV'siyle birleştirir ve `tedarik_planini_hesapla()` ile her sipariş için piyasa uyarlamalı maliyet ve en uygun tedarikçiyi üretir. Hesaplamalarda pandas kullanılır.

## Girdiler
- Doğrulanmış piyasa verisi (`ajan2-alma` çıktısı)
- Sipariş CSV'si (`--siparisler`), sütunlar: `siparis_id`, `tedarikci`, `ilgili_emtia`, `teslimat_limani`, `para_birimi`, `miktar`, `birim_fiyat_tl`, `toplam_tutar_tl`, `teslimat_durumu`

## Hesaplama kuralları
1. **Kur değişimi (%):** `(güncel_satış - baz_kur) / baz_kur * 100`. Baz kurlar (TCMB döviz satış, 01.12.2026): USD 50,8380, EUR 55,4804, TRY için 0. `--baz-usd` ve `--baz-eur` ile değiştirilebilir.
2. **Emtia sapması (%):** Ajan 1'deki `gunluk_degisim_yuzde`. Eşleşen emtia yoksa 0.
3. **Liman riski:** `risk_katsayisi` (yoksa 1,0). Liman durumu `Normal` değilse veya katsayı 1,15'ten büyükse `liman_aksama_riski` doğru olur.
4. **Piyasa uyarlamalı birim fiyat:** `birim_fiyat * (1 + kur/100) * (1 + emtia/100) * (1 + (risk-1) * 0,1)`; toplam tutar = birim fiyat × miktar.
5. **Önerilen tedarikçi:** Emtia bazında her tedarikçi için `skor = ortalama_birim_fiyat * (1 + gecikme_orani * 0,5)` hesaplanır; en düşük skor seçilir. Gecikme oranı `teslimat_durumu == Gecikmiş` oranıdır.
6. **Döviz maruziyeti:** `TRY` dışındaki siparişlerin uyarlanmış toplamının genel toplama oranı.

## Çıktı
Her satırda kaynak (sipariş dosyası + kur + emtia + liman) ve üretim zamanı taşınır; özet bölümünde toplam baz maliyet, toplam uyarlanmış maliyet, döviz maruziyeti, referans kurlar ve en büyük kur/emtia sapması bulunur.

## Nasıl çalıştırılır
```
python src/ajan2_analiz.py --piyasa runs/<oturum-id>/ajan1.json --siparisler data/siparisler_ajan2.csv --cikti runs/<oturum-id>/ajan2.json
```

**Tazelik kuralı:** Ajan 1 çıktısı en fazla 72 saatlik olabilir. Daha eskiyse Ajan 2 gerekçeli red zarfı yazar; bu durumda sınır gevşetilmez, Ajan 1 yeniden çalıştırılır (`ajan1-teslim`).

## Adımlar
1. `ajan2-alma` geçtiyse siparişleri `pandas.read_csv` ile oku.
2. Her satır için kur, emtia ve liman bilgisini eşleştir.
3. Uyarlanmış fiyatı ve liman riskini hesapla.
4. Emtia bazında önerilen tedarikçiyi belirle.
5. Sonucu `ajan2-teslim`'e devret.

## Sipariş CSV'si
`data/siparisler_ajan2.csv`, `python src/siparis_ajan2_uret.py` ile üretilir. Emtia ve liman adları Ajan 1 ile birebir aynıdır. `para_birimi`, `ilgili_emtia` veya `teslimat_limani` sütunu yoksa çalışma açık hata ile durur.

## Bilinen sınır
Kategori-emtia, bölge-liman ve para birimi atamaları sentetik veri varsayımıdır. Piyasa verisinde bulunmayan emtia veya liman için sapma ve risk 0 / 1,0 kabul edilir.
