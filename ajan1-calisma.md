# Ajan 1 — elle çalıştırma kanıtı

## 2026-12-03T11:49:27+03:00

Komut:

```
python src/ajan1.py --log logs/ajan1-calisma.md
```

Çıktı:

```
Tamam: 240 kayıt → data/ajan1-cikti.json (ajan1 → ajan2, aşama: alma)
İlk kayıt: {"siparis_id": "SIP-0001", "siparis_tarihi": "2026-01-03", "tedarikci": "Anadolu Tedarik A.Ş.", "urun_kategorisi": "Ambalaj", "depo_bolgesi": "İç Anadolu", "miktar": 3496, "birim_fiyat_tl": 9.64, "toplam_tutar_tl": 33701.44, "teslim_suresi_gun": 4, "teslimat_durumu": "Zamanında"}
```

## Not

Bu çalıştırma, Claude'un kod ortamında gerçek `data/tedarik_siparisleri.csv` (240 satır, 10 alan) ile yapıldı. Ortamın internet erişimi olmadığı için `--canli` (tarayıcıyla canlı kur) bu kayıtta **yoktur**; `src/canli_veri.py` hazırdır ve internet erişimi olan bir makinede `python src/ajan1.py --canli --log logs/ajan1-calisma.md` ile çalıştırılıp kayda eklenmelidir.
