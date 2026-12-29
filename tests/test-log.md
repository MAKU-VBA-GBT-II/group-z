# Test Senaryoları — Görev 2 (Tedarik)

Hazırlayan: Serra Erdem (DQ) · Test edilen dosya: `data/tedarik_siparisleri.csv` · Üretici: `src/veri_uret.py` · Şema: `docs/veri-sozlugu.md`

T1–T7 sonuçları `tests/test-log.md` içindeki 27.10.2026 çalıştırmasından alınmıştır (veri dosyası commit `1745296`, 240 satır × 10 sütun). T8–T10 parametre senaryolarıdır; çalıştırıldıkça doldurulur.

| No | Kategori | Senaryo | Beklenen sonuç | Gerçekleşen sonuç |
|----|----------|---------|----------------|-------------------|
| T1 | Dosya var mı | `data/tedarik_siparisleri.csv` repoda mevcut ve UTF-8 olarak açılabiliyor mu? | Dosya vardır, hata vermeden okunur, ayraç `,` ve ondalık ayraç `.` | Geçti: dosya açıldı, 240 kayıt satırı okundu |
| T2 | Satır sayısı | Başlık satırı hariç kayıt sayısı sayılır. | 240 satır; `siparis_id` değerleri benzersiz, `SIP-0001` … `SIP-0240` | Geçti: 240 satır, 240 benzersiz `siparis_id` |
| T3 | Sütunlar | Başlık satırı kontrol edilir. | 10 sütun, bu sırayla: `siparis_id, siparis_tarihi, tedarikci, urun_kategorisi, depo_bolgesi, miktar, birim_fiyat_tl, toplam_tutar_tl, teslim_suresi_gun, teslimat_durumu` | Geçti: 10 sütun, sıra beklenenle aynı |
| T4 | Tipler / aralıklar | `siparis_tarihi` biçimi ve aralığı kontrol edilir. | Tüm değerler `YYYY-MM-DD` biçiminde ve 2026-01-01 – 2026-09-30 arasında | Geçti: 2026-01-03 – 2026-09-29 |
| T5 | Tipler / aralıklar | `miktar`, `birim_fiyat_tl`, `teslim_suresi_gun` kontrol edilir. | `miktar` tam sayı ve ≥ 10; `birim_fiyat_tl` > 0 (2 ondalık); `teslim_suresi_gun` tam sayı ve 2–18 arası | Geçti: üç kural da sağlanıyor |
| T6 | Tipler / tutarlılık | Her satırda `toplam_tutar_tl = miktar × birim_fiyat_tl` kontrol edilir; boş değer aranır. | Fark ≤ 0,01 TL; hiçbir alanda boş (eksik) değer yok | Geçti: en büyük fark 0,0000 TL; boş değer 0 |
| T7 | Kategori değerleri | `tedarikci`, `urun_kategorisi`, `depo_bolgesi`, `teslimat_durumu` benzersiz değerleri listelenir. | `tedarikci` 6 değer; `urun_kategorisi` 5 değer (Hammadde, Ambalaj, Elektronik, Kimyasal, Yedek Parça); `depo_bolgesi` 5 değer (Marmara, Ege, İç Anadolu, Akdeniz, Karadeniz); `teslimat_durumu` yalnızca Zamanında, Gecikmiş, Kısmi Teslim | Geçti: 6 / 5 / 5 / 3 değer |
| T8 | Parametre davranışı | `python src/veri_uret.py` iki kez çalıştırılır (varsayılan seed=42) ve iki çıktı karşılaştırılır. | İki dosya birebir aynıdır (tekrarlanabilirlik) | |
| T9 | Parametre davranışı | `python src/veri_uret.py --seed 42 --satir 300` çalıştırılır. | Çıktıda 300 satır vardır; sütunlar, tipler ve aralıklar T3–T7 ile aynıdır | |
| T10 | Parametre davranışı | `python src/veri_uret.py --seed 7` çalıştırılır ve seed=42 çıktısıyla karşılaştırılır. | İçerik farklıdır, ama şema ve kurallar (T3–T7) aynı kalır | |

## Temiz klasör provası (Serra, Windows)

- Tarih/saat: 24.12.2026 Perşembe, 11:22 (ikinci çalıştırma sırasındaki saat)
- İşletim sistemi: Microsoft Windows 11 Pro
- Python sürümü: 3.13.7
- Denenen commit: `032c36b` (main, #96 merge'ü)
- Yöntem: boş bir klasöre (`temiz-prova`) `git clone` yapıldı, yalnızca README adımları izlendi.

### Çalıştırılan komutlar ve sonuç

| No | Komut | Sonuç |
|----|-------|-------|
| 1 | `python baslat.py --sadece-kur` | Kurulum tamamlandı, süre not edilmedi. Playwright Chromium bu bilgisayarda daha önce indirilmişti, indirme süresi gerçek bir temiz kurulumdan kısa olabilir.
| 2 | `python baslat.py --sadece-kur` (ikinci çalıştırma) Kurulum zaten yapılmış, atlanıyor.
| 3 | `python tests/test_cekirdek.py` (README'deki komut, sistem Python'u) | 11 test, OK, 5.668 sn |
| 4 | `.venv\Scripts\python.exe -m pytest tests/test_cekirdek.py tests/test_ajan1_topla.py tests/test_ajan2.py tests/test_ajan3.py -v` | 33 passed, 3 subtests passed, 8.89 sn |

### Eksikler
- Gerçek ajan koşusu yapılamadı: ajan aracı (vibe/claude/codex) bu bilgisayarda kurulu değil.
- Prova tek bir Windows bilgisayarında yapıldı, macOS/Linux denenmedi (CI üç işletim sistemini koşuyor).
- README adımlarında takılan yer olmadı.
---

## Temiz Kurulum Provası (#89) — 2026-12-24
- **Test Eden:** Baki Korkmaz
- **Klasör:** C:\group-z-temiz-kurulum (main temiz klonu)
- **Çalıştırılan adımlar ve sonuç:**
  - git clone https://github.com/MAKU-VBA-GBT-II/group-z.git group-z-temiz-kurulum → Başarılı
  - python tests/test_cekirdek.py → Başarılı (Ran 11 tests in 3.483s, OK)
  - pip install playwright / playwright install chromium → README adımları incelendi

### Temiz Kurulum Provasi Guncellemesi (#89) - 2026-12-27
- **Test Eden:** Baki Korkmaz
- **Isletim Sistemi:** Windows 11 (win32, Python 3.14.0)
- **Klasor:** C:\group-z-temiz-kurulum (docs/temiz-kurulum-89)
- **Calistirilan adimlar ve sonuc:**
  - `python baslat.py --sadece-kur` -> Basarili (.venv olusturuldu, requirements.txt ve Playwright Chromium kuruldu)
  - `python -m pytest tests/ --ignore=tests/test_calistir.py` -> Basarili (44 passed in 9.27s: test_ajan1_topla, test_ajan2, test_ajan3, test_cekirdek, test_web_gui, test_web_ipc)
  - Playwright test komutlari -> calistirilmadi
