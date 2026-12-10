---
name: fe-gorsel
description: Tedarik sipariş verisinden aylık sipariş ve kategori tutarı grafiklerini üretir.
---

## Girdi Dosyası
- `data/tedarik_siparisleri.csv`: BE tarafından üretilen 240 satırlık tedarik verisi.

## Çıktı Yolları
- `visuals/zaman_serisi.png`: Aylık sipariş hacmi.
- `visuals/kirilim.png`: Kategori bazlı toplam harcama.

## Adımlar
1. `data/tedarik_siparisleri.csv` dosyasının mevcut olduğundan emin olun.
2. `pandas` ve `matplotlib` kütüphanelerinin yüklü olduğunu kontrol edin.
3. Betiği çalıştırarak görselleri güncelleyin.

## Çalıştırma Komutu
```powershell
python src/grafik_uret.py
```