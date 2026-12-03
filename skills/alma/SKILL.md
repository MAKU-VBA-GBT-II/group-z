---
name: "alma"
description: Ajan 1 (alma aşaması). Tedarik sipariş verisini data/tedarik_siparisleri.csv'den okur, istenirse tarayıcıyla canlı USD/TRY kuru çeker ve docs/mesaj-bicimi.md şemasına uygun mesajı Ajan 2'ye üretir. Ajan 2'den red zarfı gelirse okur. Sipariş verisini ajan zincirine sokmak veya Ajan 1 çıktısını yeniden üretmek istendiğinde kullan.
---

# alma — Ajan 1: veriyi al, mesaja çevir

## Ne yapar
`src/ajan1.py` CSV'yi okur ve `asama: alma` mesajı üretir (gönderen `ajan1`, alıcı `ajan2`). Mesaj `data/ajan1-cikti.json` dosyasına yazılır. Kendi mesajını şemaya göre doğrulamadan göndermez.

## Kullanılan dosyalar
| Dosya | Rol |
|-------|-----|
| `src/ajan1.py` | Alma betiği (standart kütüphane; `--canli` için Playwright) |
| `src/canli_veri.py` | Tarayıcıyla canlı kur çeker (TCMB, ABD DOLARI) |
| `data/tedarik_siparisleri.csv` | Girdi (BE rolünün ürettiği sentetik veri) |
| `data/ajan1-cikti.json` | Çıktı: Ajan 2'ye giden mesaj |
| `docs/mesaj-bicimi.md` | Mesaj şeması (kaynak gerçek) |

## Mesaj kuralları
- Sabit zarf alanları: `mesaj_id`, `gonderen`, `alici`, `asama`, `zaman`, `kaynak`, `durum`.
- `icerik` alanları kaynak veriden gelir; CSV'nin 10 alanı özgün adlarıyla ve değerleriyle taşınır (PM kararı, PR #37): `siparis_id` `SIP-0001` biçiminde, `tedarikci` firma adı, ikisi de metin.
- `data/ornek-ajan1.json` yalnızca örnektir; alan adları oradan alınmaz.
- Canlı kur varsa `icerik.canli_kur` altına eklenir; zarf alanlarını değiştirmez.

## Çalıştırma
Repo kök dizininden:

```bash
python src/ajan1.py
python src/ajan1.py --canli --log logs/ajan1-calisma.md
```

`--canli` için bir kez: `pip install playwright` ve `playwright install chromium`.

## Adım adım talimat
1. **Girdiyi kontrol et.** `data/tedarik_siparisleri.csv` yoksa önce BE'nin `python src/veri_uret.py` adımı çalışmalıdır.
2. **Betiği çalıştır.** `python src/ajan1.py` → "Tamam: 240 kayıt" satırı görülmeli.
3. **Çıktıyı doğrula.** `data/ajan1-cikti.json` içinde 8 zarf alanı ve `icerik.kayitlar` (240 kayıt) olmalı.
4. **Canlı veriyi ekle (gerekirse).** `--canli` ile kur çekilir. Sayfa açılamaz veya "ABD DOLARI" satırı bulunamazsa betik hata verip durur; sahte değer yazmaz.
5. **Kanıtı kaydet.** `--log logs/ajan1-calisma.md` komutu ve çıktıyı dosyaya ekler.
6. **Red gelirse oku.** `python src/ajan1.py --red <dosya.json>` gerekçeyi ve kanıtı (alan, beklenen, gelen) özetler. Gerekçesiz ya da eksik alanlı red geçersiz sayılır.

## Notlar
- Alan listesi değişirse Ajan 2 sahibiyle önce onaylaşılmalıdır; Ajan 2 alanları metin okur.
- `mesaj_id` varsayılan `m-0001`; yeniden gönderimde `--mesaj-id` ile değiştirilir.
