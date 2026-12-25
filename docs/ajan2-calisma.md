> Elle yazılmış not, oturum kaydı değildir.
>
> Aşağıdaki senaryolar elle yazılmış eski test verisiyle çalıştırılmıştır. Bu veri `data/` altından kaldırılmıştır; güncel komut `skills/ajan2-isleme/SKILL.md` içindedir.

# Ajan 2 çalıştırma kaydı
Aracı: `src/ajan2_analiz.py` (Python 3.13, pandas). Ortam: Windows, VS Code terminali.

## Veri hazırlığı ve varsayım
`data/tedarik_siparisleri.csv` Ajan 2 kodunun beklediği `ilgili_emtia`, `teslimat_limani` ve `para_birimi` sütunlarını içermiyor. Orijinal dosya değiştirilmedi. `data/siparisler_ajan2.csv` adlı bir kopya üretildi (240 satır). Eşleme sentetik veri için bir varsayımdır:
- `ilgili_emtia`: `urun_kategorisi` değeri; `Hammadde` -> `Çelik`
- `teslimat_limani`: `depo_bolgesi` değeri; `Akdeniz` -> `Mersin`
- `para_birimi`: `Elektronik` -> `USD`, `Yedek Parça` -> `EUR`, diğerleri `TRY`

Piyasa verisinde yalnızca `Çelik` emtiası ve `Mersin` limanı olduğu için diğer satırlarda emtia sapması ve liman riski 0 kalır.

## Senaryo A: normal akış (onay)
Girdi: `data/ajan1_cikti.json` (Ajan 1 çıktısı), `data/siparisler_ajan2.csv`
Komut: kaldırıldı (bayatlık sınırı gevşetilerek çalıştırılmıştı).

Çıktı:
```
[AJAN 2 ONAY] 240 sipariş işlendi | Uyarlanmış toplam: 11,548,098.78 TL -> data/ajan2_onay_cikti.json
```
Üretilen dosya: `data/ajan2_onay_cikti.json`
Not: Bu koşuda bayat veri sınırı gevşetilmişti; bu yöntem artık kullanılmıyor, 72 saat kuralı geçerli.

## Senaryo B: bozuk girdi (gerekçeli red)
Girdi: `data/ajan1_bozuk.json`. `ajan1_cikti.json`'un kopyası; `uretim_zamani` 2026-11-01 yapıldı (bayat), `icerik.kurlar[0].kaynak` boşaltıldı.
Komut:
```
python src/ajan2_analiz.py --piyasa data/ajan1_bozuk.json --siparisler data/siparisler_ajan2.csv --cikti data/ajan2_red_cikti.json
```
Çıktı:
```
[AJAN 2 RED] İş geri gönderildi -> data/ajan2_red_cikti.json
  Gerekçe: uretim_zamani (<= 72 saatlik güncel veri beklenirken 2026-11-01T10:00:00+03:00 (831.1 saat önce)); icerik.kurlar[0].kaynak (geçerli kaynak URL beklenirken )
```
Üretilen dosya: `data/ajan2_red_cikti.json` (`durum: red`, `gerekce`, `sorunlu_alanlar`)

## Gözlem: şema uyuşmazlığı
`data/ornek-ajan1.json` ile Ajan 2 kodu çalıştırıldığında da red alındı: örnek dosya `durum: kabul` ve `zaman` kullanıyor, kod `durum: onay` ve `uretim_zamani` bekliyor (`docs/mesaj-bicimi.md` ile kod arasındaki alan adı farkı).