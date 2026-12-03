# Yönetici Tedarik Risk Denetim Raporu (Ajan 3)

- **Rapor Kimliği:** `msg-a3-onay-20261203113240`
- **Referans Plan:** `msg-a2-20261203112000`
- **Denetim Durumu:** **ONAYLANDI** (Düşük / Kabul Edilebilir)
- **Üretim Zamanı:** `2026-12-03T11:32:40+03:00`
- **Veri Kaynağı:** `data/tedarik_siparisleri.csv + data/ajan1_gercek_cikti.json` (Denetim girdisi: `data/ajan3_girdi_onay.json`)

## 1. Maliyet ve Kur Maruziyeti Özeti

| Gösterge | Değer | Kaynak | Zaman |
|---|---|---|---|
| Denetlenen Sipariş Sayısı | 4 | `data/ajan3_girdi_onay.json` | `2026-12-03T11:32:40+03:00` |
| Baz Maliyet Toplamı (TL) | 203,479.70 TL | `data/tedarik_siparisleri.csv + data/ajan1_gercek_cikti.json` | `2026-12-03T11:20:00+03:00` |
| Piyasa Uyarlanmış Maliyet (TL) | 209,427.67 TL | `data/tedarik_siparisleri.csv + data/ajan1_gercek_cikti.json` | `2026-12-03T11:20:00+03:00` |
| Döviz Maruziyet Oranı | %83.84 | `data/tedarik_siparisleri.csv + data/ajan1_gercek_cikti.json` | `2026-12-03T11:20:00+03:00` |
| Referans USD/TRY · EUR/TRY | 35.42 · 38.65 | `data/tedarik_siparisleri.csv + data/ajan1_gercek_cikti.json` | `2026-12-03T11:20:00+03:00` |
| Maks. Kur Değişimi (Eşik: ±%10.0) | %2.67 | `data/ajan3_girdi_onay.json` | `2026-12-03T11:32:40+03:00` |
| Maks. Emtia Sapması (Eşik: ±%15.0) | %4.2 | `data/ajan3_girdi_onay.json` | `2026-12-03T11:32:40+03:00` |

## 2. Emtia Bazlı Harcama Dağılımı

| Emtia | Sipariş Adedi | Uyarlanmış Toplam (TL) | Kaynak | Zaman |
|---|---:|---:|---|---|
| Alüminyum | 1 | 83,710.95 | `data/tedarik_siparisleri.csv + https://www.tcmb.gov.tr/kurlar/today.xml + https://tradingeconomics.com/commodities + https://denizcilik.uab.gov.tr/duyurular` | `2026-12-03T11:20:00+03:00` |
| Plastik / Polietilen | 2 | 41,169.36 | `data/tedarik_siparisleri.csv + https://tradingeconomics.com/commodities + https://denizcilik.uab.gov.tr/duyurular, data/tedarik_siparisleri.csv + https://www.tcmb.gov.tr/kurlar/today.xml + https://tradingeconomics.com/commodities + https://denizcilik.uab.gov.tr/duyurular` | `2026-12-03T11:20:00+03:00` |
| Çelik | 1 | 84,546.91 | `data/tedarik_siparisleri.csv + https://www.tcmb.gov.tr/kurlar/today.xml + https://tradingeconomics.com/commodities + https://denizcilik.uab.gov.tr/duyurular` | `2026-12-03T11:20:00+03:00` |

## 3. Önerilen Tedarikçi Tahsis Dağılımı

| Önerilen Tedarikçi | Atanan Sipariş Sayısı | Kaynak | Zaman |
|---|---:|---|---|
| Anadolu Tedarik A.Ş. | 1 | `data/tedarik_siparisleri.csv + https://tradingeconomics.com/commodities + https://denizcilik.uab.gov.tr/duyurular` | `2026-12-03T11:20:00+03:00` |
| Marmara Endüstri | 1 | `data/tedarik_siparisleri.csv + https://www.tcmb.gov.tr/kurlar/today.xml + https://tradingeconomics.com/commodities + https://denizcilik.uab.gov.tr/duyurular` | `2026-12-03T11:20:00+03:00` |
| Trakya Paketleme | 2 | `data/tedarik_siparisleri.csv + https://www.tcmb.gov.tr/kurlar/today.xml + https://tradingeconomics.com/commodities + https://denizcilik.uab.gov.tr/duyurular` | `2026-12-03T11:20:00+03:00` |

## 4. Yönetici Tavsiyesi

- Döviz kuru ve emtia sapmaları belirlenen risk eşiklerinin altında kaldığından plan satın alma onayına uygundur (Kaynak: `data/ajan3_girdi_onay.json`, Zaman: `2026-12-03T11:32:40+03:00`).
- Döviz maruziyeti yüksek kalemlerde önerilen düşük gecikmeli tedarikçilere öncelik verilmesi tavsiye edilir (Kaynak: `data/tedarik_siparisleri.csv + data/ajan1_gercek_cikti.json`, Zaman: `2026-12-03T11:20:00+03:00`).
