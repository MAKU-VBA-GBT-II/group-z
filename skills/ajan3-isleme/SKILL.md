---
name: ajan3-isleme
description: Ajan 2 planındaki her sipariş satırını kur sıçraması (%10), emtia sapması (%15) ve liman aksama riski kurallarına göre denetler; uygun satırlar için emtia ve tedarikçi özetlerini hesaplar.
---

# ajan3-isleme — Risk Eşikleri Denetimi ve Özet Hesaplama

## Ne yapar
Ajan 3 hattının **2. aşamasıdır**. `skills/ajan3-alma/SKILL.md` doğrulamasından geçen tedarik tahsis planındaki her siparişi `src/ajan3_denetim.py` içindeki `denetim_calistir()` fonksiyonu ile üç risk kuralına göre denetler. İhlal varsa ihlal listesini toplayıp teslim aşamasına onay + uyarı zarfı için aktarır; tüm satırlar eşiklerin altındaysa emtia bazlı harcama ve önerilen tedarikçi dağılımını hesaplar.

## Kullandığı dosyalar
| Dosya | Rol |
|---|---|
| `src/ajan3_denetim.py` | Risk denetim motoru (`denetim_calistir`) |
| `data/ajan3_girdi_onay.json` (veya `runs/<oturum-id>/ajan2.json`) | Doğrulanmış Ajan 2 girdi planı |

## Risk denetim kuralları
Her sipariş satırı (`icerik.tedarik_plani[]`) için aşağıdaki üç kural ayrı ayrı kontrol edilir:

| Kural | Alan | Varsayılan Eşik / Koşul | İhlal Koşulu |
|---|---|---|---|
| **Kur sıçraması** | `kur_degisim_yuzde` | `±%10.0` (`--kur-esik 10.0`) | `abs(kur_degisim_yuzde) > kur_esik` |
| **Emtia fiyat sapması** | `emtia_fiyat_sapma_yuzde` | `±%15.0` (`--emtia-esik 15.0`) | `abs(emtia_fiyat_sapma_yuzde) > emtia_esik` |
| **Liman aksama riski** | `liman_aksama_riski`, `liman_risk_katsayisi` | `liman_aksama_riski == False` ve `liman_risk_katsayisi < 1.5` | `liman_aksama_riski == True` **veya** `liman_risk_katsayisi >= 1.5` |

Not: Sınır değerler (`abs(kur_degisim_yuzde) == 10.0`, `abs(emtia_fiyat_sapma_yuzde) == 15.0`, `liman_risk_katsayisi == 1.49` ve `liman_aksama_riski == False`) kabul edilir; eşik aşıldığında ihlal kaydı oluşturulur.

## Hesaplanan denetim özetleri (ihlal yoksa)
1. **Emtia özeti (`emtia_ozeti`):** `ilgili_emtia` bazında sipariş adedi, toplam `toplam_tutar_tl`, satır kaynakları (`kaynak`) ve zaman damgası (`uretim_zamani`).
2. **Önerilen tedarikçi dağılımı (`onerilen_tedarikci_dagilimi`):** `onerilen_tedarikci` bazında atanan sipariş sayısı ve izlenebilirlik (`onerilen_tedarikci_iz`).
3. **Kurallar kaydı (`denetim_kurallari`):** Çalıştırmada kullanılan `kur_sicrama_esik_yuzde`, `emtia_sapma_esik_yuzde` ve `liman_maks_katsayi` (`1.5`).

## Nasıl çalıştırılır
Varsayılan eşiklerle:

```bash
python src/ajan3_denetim.py --girdi data/ajan3_girdi_onay.json --cikti data/ajan3_onay_cikti.json --rapor reports/ajan3_onay_raporu.md
```

Özel eşiklerle çalıştırmak için:

```bash
python src/ajan3_denetim.py --girdi runs/<oturum-id>/ajan2.json --kur-esik 10.0 --emtia-esik 15.0
```

## Adım adım talimat
1. `plan_girdisini_dogrula()` adımının başarıyla geçtiğinden emin ol.
2. Tüm plan satırları üzerinde kur (%10), emtia (%15) ve liman aksama kontrollerini çalıştır.
3. En az bir ihlal varsa `siparis_id`, `alan`, `beklenen` ve `gelen` bilgilerini `ihlal_listesi`ne kaydet ve onay + uyarı kararıyla `skills/ajan3-teslim/SKILL.md` aşamasına aktar.
4. İhlal yoksa `emtia_ozeti` ve `onerilen_tedarikci_dagilimi` özetlerini hesaplayıp onay kararıyla `skills/ajan3-teslim/SKILL.md` aşamasına geç.


> Not (#107): Risk eşiği aşımları red yerine onay + uyarı olarak raporlanır.
