---
name: ajan2-teslim
description: Tedarik planını mesaj biçimine uygun onay JSON'u olarak Ajan 3'e teslim eder; her satırda kaynak ve üretim zamanı taşır.
---

# ajan2-teslim: Çıktıyı Hazırlama ve Teslim

## Ne yapar
`ajan2-isleme` sonucunu Ajan 3'ün okuyacağı JSON zarfı olarak yazar. Girdi reddedildiyse bunun yerine `ajan2-alma`'nın red zarfı yazılır ve Ajan 1'e döner.

## Onay zarfı (Ajan 3'e)
- `mesaj_id`: `msg-a2-<zaman>`
- `gonderen: ajan2`, `alici: ajan3`, `asama: teslim`, `durum: onay`
- `uretim_zamani`, `kaynak` (sipariş + piyasa dosyası), `referans_mesaj_id` (Ajan 1 mesajı)
- `icerik.ozet`: sipariş sayısı, baz ve uyarlanmış maliyet, döviz maruziyeti, referans kurlar, en büyük kur/emtia sapması, kaynak, üretim zamanı
- `icerik.tedarik_plani`: her sipariş için tedarikçi, önerilen tedarikçi, emtia, liman, para birimi, miktar, baz ve uyarlanmış birim fiyat, toplam, kur değişimi, emtia sapması, liman risk katsayısı, aksama riski, kaynak, üretim zamanı

## Kural
Her sayının kaynağı ve üretim zamanı satırda bulunur. Eksik izlenebilirlik Ajan 3'ün `ajan3-alma` aşamasında red sebebidir.

## Dosyalar
| Dosya | Rol |
|---|---|
| `runs/<oturum-id>/ajan2.json` | Onay çıktısı (Ajan 3 girdisi) |
| `data/ajan2_red_cikti.json` | Red çıktısı (Ajan 1'e geri) |
| `logs/ajan2-calisma.md` | Elle çalıştırma kanıtı |

## Nasıl çalıştırılır
```
python src/ajan2_analiz.py --piyasa <piyasa.json> --siparisler <siparisler.csv> --cikti <cikti.json>
```
Terminalde `[AJAN 2 ONAY]` veya `[AJAN 2 RED]` satırı görünür.

## Adımlar
1. Alma aşaması reddettiyse red zarfını yaz, dur.
2. Aksi hâlde onay zarfını `icerik.ozet` ve `icerik.tedarik_plani` ile yaz.
3. Çıktı yolunu ve komutu `logs/ajan2-calisma.md`'ye işle.

## Bilinen sınır
Alan adları kodla uyumludur (`uretim_zamani`, `durum: onay`, `sorunlu_alanlar`); `docs/mesaj-bicimi.md` ise `zaman`, `durum: kabul`, `kanit` kullanır. Uyum kararı PM'e bırakılmıştır.