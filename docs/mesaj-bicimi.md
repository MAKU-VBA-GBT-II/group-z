# Mesaj Biçimi (Ajanlar Arası Şema)

Sürüm: 1.1 · Hazırlayan: İrem Deneri (PM) · Sektör: Tedarik
Güncelleme: Duyuru 12 uyumluluğu (Ajan 3 Red Zarfı ve Onay Akışı)

## Amaç
Ajan 1 → Ajan 2 → Ajan 3 zincirinde ara dosyaların ortak biçimi.

## Mesaj şeması (JSON)
| Alan | Tip | Zorunlu | Açıklama |
|---|---|---|---|
| mesaj_id | metin | evet | Benzersiz kimlik, örn. `m-0001` |
| gonderen | metin | evet | `ajan1`, `ajan2` veya `ajan3` |
| alici | metin | evet | Geçerli değerler: `ajan1`, `ajan2`, `ajan3` veya `cekirdek`. Zincirde bir sonraki ajan yazılır; Ajan 3'ün onay çıktısında alıcı `cekirdek` olur |
| asama | metin | evet | `alma`, `isleme` veya `teslim` |
| zaman | metin | evet | ISO 8601, örn. `2026-12-01T10:00:00+03:00` |
| kaynak | metin | evet | Verinin geldiği yer |
| icerik | nesne | evet | Aşamaya özgü veri |
| durum | metin | evet | Geçerli değerler: `kabul`, `onay` veya `red`. Ajan 1 başarıda `kabul` yazar; Ajan 2 ve Ajan 3 başarıda `onay` yazar (ikisi de geçerli onay değeridir); red için her zaman `red` |

## Geri gönderme (Red) zarfı
Bir ajan gelen mesajı reddederse `durum: "red"` olan bir zarf döner:

| Alan | Tip | Zorunlu | Açıklama |
|---|---|---|---|
| mesaj_id | metin | evet | Reddedilen mesajın kimliği |
| gonderen | metin | evet | Reddeden ajan |
| alici | metin | evet | Reddedilen (mesajı gönderen) ajan — onay + uyarı zarfında alıcı, hedef ajan ile aynıdır |
| durum | metin | evet | `red` |
| hedef_ajan | metin | evet | Düzeltmeyi yapacak olan hedef (`ajan1`|`ajan2`) |
| gerekce | metin | evet | Neden reddedildi (somut, ölçülebilir) |
| sorunlu_alanlar | liste | evet | Hatalı alanlar (alan, beklenen, gelen) |
| zaman | metin | evet | ISO 8601 |

## Örnekler
- Başarılı: `runs/oturum-002/ajan1.json`, `runs/<oturum-id>/ajan2.json`
- Red: `data/ajan3_red_cikti.json`


### Ajan 3 Risk Uyarıları Şeması (`#107`)
Risk eşiği aşımları `red` yerine `onay` + `uyarilar` listesi olarak döner.
- `ihlal_sayisi`: Toplam uyarı adedi.
- `risk_durumu`: `dusuk` (0 uyarı), `orta` (1–2 uyarı), `yuksek` (3+ uyarı).
- Her uyarı nesnesinde `siparis_no`, `neden`, `etki_tl`, `oneri` alanları bulunur.

