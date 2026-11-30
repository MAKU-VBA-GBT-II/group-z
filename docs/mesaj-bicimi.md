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

## Geri gönderme zarfı
Bir ajan gelen mesajı reddederse aynı `mesaj_id` ile, `durum: "red"` olan bir zarf geri gönderir:

| Alan | Tip | Zorunlu | Açıklama |
|---|---|---|---|
| mesaj_id | metin | evet | Reddedilen mesajın kimliği |
| gonderen | metin | evet | Reddeden ajan |
| alici | metin | evet | Mesajı gönderen ajan |
| durum | metin | evet | Her zaman `red` |
| gerekce | metin | evet | Neden reddedildi (somut, ölçülebilir) |
| kanit | nesne | evet | Hatalı alan, beklenen değer, gelen değer |
| zaman | metin | evet | ISO 8601 |

Gerekçesiz red geçersizdir.

## Örnek
Örnek ara dosyalar: `data/ornek-ajan1.json` (alma çıktısı), `data/ornek-ajan2.json` (işleme çıktısı ve bir red zarfı).
