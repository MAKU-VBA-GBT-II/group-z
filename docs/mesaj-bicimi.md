# Mesaj Biçimi (Ajanlar Arası Şema)

Sürüm: 1.0 · Hazırlayan: İrem Deneri (PM) · Sektör: Tedarik

## Amaç
Ajan 1 → Ajan 2 → Ajan 3 zincirinde ara dosyaların ortak biçimi. Her ajan bir önceki ajanın çıktısını bu şemaya göre okur, kendi çıktısını bu şemaya göre yazar.

## Mesaj şeması (JSON)
| Alan | Tip | Zorunlu | Açıklama |
|---|---|---|---|
| mesaj_id | metin | evet | Benzersiz kimlik, örn. `m-0001` |
| gonderen | metin | evet | `ajan1`, `ajan2` veya `ajan3` |
| alici | metin | evet | Bir sonraki ajan |
| asama | metin | evet | `alma`, `isleme` veya `teslim` |
| zaman | metin | evet | ISO 8601, örn. `2026-12-01T10:00:00+03:00` |
| kaynak | metin | evet | Verinin geldiği yer (URL veya dosya yolu) |
| icerik | nesne | evet | Aşamaya özgü veri (örnek aşağıda) |
| durum | metin | evet | `kabul` veya `red` |

## Geri gönderme (red) zarfı — Duyuru 12

Ajan 2 (eksik alan, bayat tarih, uyumsuz birim) veya Ajan 3 (denetim eşiği geçilmediğinde,
tutarsız veya doğrulanamayan veride) işi aşağıdaki zarfla geri gönderir:

| Alan | Tip | Zorunlu | Açıklama |
|---|---|---|---|
| mesaj_id | metin | evet | Red zarfının benzersiz kimliği; reddedilen mesaj `referans_mesaj_id` alanında taşınır |
| gonderen | metin | evet | Reddeden ajan (`ajan2` veya `ajan3`) |
| alici | metin | evet | Mesajı gönderen ajan |
| durum | metin | evet | Her zaman `red` |
| hedef_ajan | metin | evet | İşin geri gönderileceği ajan: `ajan1`, `ajan2` veya `ajan3` |
| gerekce | metin | evet | Neden reddedildi (somut ve ölçülebilir: beklenen değer, gelen değer, ihlal eşiği) |
| sorunlu_alanlar | liste | evet | Her öğe: `{"alan": ..., "beklenen": ..., "gelen": ...}` |
| zaman | metin | evet | ISO 8601 |

Gerekçesiz veya `sorunlu_alanlar` listesi boş red geçersizdir.

## Üst sınır kuralı (zorunlu)

- Geri gönderme **en fazla 2 turdur** (config.json içindeki `max_geri_gonderme` ayarıyla değiştirilebilir).
- Çekirdek, bir ajanın çıktısında `durum: "red"` okuduğunda zarftaki `hedef_ajan`'ı `gerekce`
  ve `sorunlu_alanlar` bilgisiyle yeniden çalıştırır ve tur sayacını bir artırır.
- Sayaç üst sınırı aşarsa program **çökmeden durur**; kullanıcıya son gerekçe, tur sayısı ve
  zincirin son durumu (hangi ajanın çıktısında kaldığı) gösterilir.

## Çıktı dosya yolları

Her koşu kendi klasörüne yazılır; zincir bu dosyalar üzerinden ilerler:

| Dosya | İçerik |
|---|---|
| `runs/<oturum-id>/ajan1.json` | Ajan 1 çıktısı (web veri toplama) |
| `runs/<oturum-id>/ajan2.json` | Ajan 2 çıktısı (birleştirme) veya red zarfı |
| `runs/<oturum-id>/ajan3.json` | Ajan 3 çıktısı (denetim, son rapor) veya red zarfı |
| `runs/<oturum-id>/oturum.jsonl` | Birleşik oturum kaydı (tüm araç izleri) |

## Örnek
Örnek ara dosyalar: `data/ornek-ajan1.json` (alma çıktısı), `data/ornek-ajan2.json` (işleme çıktısı ve bir red zarfı).
