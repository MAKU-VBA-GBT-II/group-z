---
name: ajan1-teslim
description: Ajan 1 çıktısını mesaj biçimine uygun JSON zarfı olarak doğrulayıp runs/<oturum-id>/ajan1.json dosyasına yazar ve Ajan 2'ye teslim eder; Ajan 2 ya da Ajan 3'ten gelen red zarfını okuyup yalnızca ilgili kaynakları yeniden toplar.
---

# ajan1-teslim: Zarf Yazma, Teslim ve Red Sonrası Yeniden Toplama

## Ne yapar
Ajan 1 hattının 3. aşamasıdır. `ajan1-isleme` kayıtlarını `docs/mesaj-bicimi.md` şemasındaki zarfa koyar, doğrular ve dosyaya yazar.

## Zarf
- `mesaj_id`: `msg-a1-<YYYYAAGGSSDDSS>`
- `gonderen: ajan1`, `alici: ajan2`, `asama: alma`, `durum: kabul`
- `zaman`: ISO 8601, saat dilimiyle
- `kaynak`: kullanılan kaynakların adları ("TCMB + Trading Economics + T.C. Denizcilik GM")
- `icerik`: `kaynaklar` (adres listesi), `kurlar`, `emtialar`, `liman_duyurulari`; `--kismi` ile eksik kaynak varsa `eksik_kaynaklar`

## Doğrulama (yazmadan önce, `mesaj_dogrula`)
1. Şemadaki 8 alanın hepsi var, tanımsız ek alan yok.
2. `gonderen` = `ajan1`, `asama` = `alma`, `durum` = `kabul` ya da `red`.
3. `zaman` ISO 8601, `icerik` nesne.
Doğrulama başarısızsa dosya yazılmaz.

## Tam ya da kısmi teslim
- **Varsayılan:** Herhangi bir kaynak başarısızsa hiçbir dosya yazılmaz, hata dönülür (çıkış kodu 1).
- **`--kismi`:** Alınabilen kaynaklarla yazılır, eksikler `icerik.eksik_kaynaklar`'a gerekçesiyle girer ve terminalde `[AJAN 1 UYARI]` görünür. Hiçbir kaynak alınamadıysa yine yazılmaz.

## Red zarfı gelirse (`--red`)
1. `red_oku()` dosyayı okur. Geçerli sayılması için `durum: red`, `hedef_ajan: ajan1`, boş olmayan `gerekce` ve liste biçiminde `sorunlu_alanlar` gerekir. Gerekçesiz red geçersizdir.
2. `etkilenen_kaynaklar()` sorunlu alan adlarından hangi kaynağın yeniden toplanacağını bulur (kur, emtia ya da liman). Eşleşme yoksa üç kaynak da yeniden toplanır.
3. Değişmeyen kaynaklar önceki `ajan1.json`'dan korunur; önceki dosya yoksa hepsi yeniden toplanır.

## Dosyalar
| Dosya | Rol |
|---|---|
| `runs/<oturum-id>/ajan1.json` | Teslim edilen zarf (Ajan 2 girdisi) |
| `runs/<oturum-id>/ajan1.json` | Örnek başarılı çıktı |
| `tests/fixtures/ajan1_bozuk.json` | Ajan 2'nin red ürettiği örnek girdi |
| `docs/mesaj-bicimi.md` | Şema |

## Nasıl çalıştırılır
```
python src/ajan1_topla.py --oturum-id oturum-01
python src/ajan1_topla.py --oturum-id oturum-01 --kismi
python src/ajan1_topla.py --red runs/oturum-01/ajan2.json --oturum-id oturum-01
```
Terminalde `[AJAN 1 BAŞARILI]`, `[AJAN 1 UYARI]` ya da `[AJAN 1 HATA]` satırı görünür. Başarı çıkış kodu 0, hata 1'dir.

## Adımlar
1. Zarfı üret ve doğrula.
2. Doğrulama geçtiyse `runs/<oturum-id>/ajan1.json` dosyasına yaz.
3. Terminal satırından sonucu ve çıktı yolunu not et.
4. Red gelirse `--red` ile yalnızca etkilenen kaynakları yeniden topla.

## Bilinen sınır
Alan adları Ajan 2 ile uyumludur: Ajan 2 hem `zaman` hem `uretim_zamani`, hem `kabul` hem `onay` kabul eder. `docs/mesaj-bicimi.md` şeması ise `kabul` ve `zaman` kullanır. Ajan 1 şemaya birebir uyar.
