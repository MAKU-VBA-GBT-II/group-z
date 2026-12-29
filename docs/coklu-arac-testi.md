# Çoklu araç denemesi (#88)

## Koşu adımları

1. `git pull`
2. OpenCode kur (Node.js gerekir): `npm install -g @opencode/cli`
3. Proje bağımlılıklarını kur: `python baslat.py --sadece-kur`
4. `.venv` ortamını etkinleştir (Windows: `.venv\Scripts\activate`, macOS/Linux: `source .venv/bin/activate`).
5. `python src/cekirdek.py` çalıştır. İş metnini boş bırak, araç olarak `opencode` seç.
6. Aynı adımı `vibe` ile tekrarla (kurulum: README).
7. Oluşan `runs/<oturum-id>/` klasörlerinde kişisel yol veya token olmadığını kontrol edip commit'le.

Not: Issue'daki iki seçenekten (`opencode acp` / Gemini CLI) OpenCode denendi; Gemini CLI denenmedi.

## Bulgular (27 ve 29 Aralık 2026)

- vibe ile zincir uçtan uca tamamlandı (27 Aralık, Ajan 3 `onay`).
- opencode 4 denemede de Ajan 3 aşamasında ücretsiz kullanım sınırına takıldı; tamamlanan koşu yok. Kayıtları depoda olan 2 deneme: `kosu-20261227_193349` (eski kodla) ve `kosu-20261229_133713` (güncel kodla). Diğer 2 deneme (`kosu-20261227_161658`, `kosu-20261227_192802`) yalnızca terminal çıktısında görüldü, kayıtları eklenmedi.
- İki araç farklı günlerde çalıştırıldı, bu yüzden piyasa verisi ve maliyetler birebir aynı değildir. İki koşu arasında `main`'deki Ajan 3 kur doğrulaması da güncellendi (#106).

29 Aralık koşusundaki Ajan 3 hatası (`oturum.jsonl`, `ajan_hatasi`):

```
ACP hatası (session/prompt): {'code': -32603, 'message': 'Internal error: Free usage limit reached. Connect a provider or subscribe to OpenCode Go to keep going, or switch models.', 'data': {'service': 'session', 'errorName': 'provider.free-limit', 'status': 429, 'retryAfterMs': 3869000}}
```

## Karşılaştırma

| Ölçüt | vibe-acp | opencode acp |
|---|---|---|
| Sürüm / model | vibe 3.2.9 (kayıtta model adı yok) | OpenCode 2.6.7, ücretsiz katman (kayıtta model adı yok) |
| Kurulum | Windows: `uv` kurulumu, `uv tool install mistral-vibe`, `vibe --setup` (tarayıcıdan Mistral hesabıyla giriş) | Windows: Node.js 26.15.1, `npm install -g @opencode/cli`; `config.json` içindeki hazır `opencode` tanımı |
| Toplam süre | Tamamlandı: 4 dk 50 sn (izin bekleme süreleri dahil). Ajan 1 118 sn, Ajan 2 67 sn, Ajan 3 105 sn | Tamamlanamadı. Ajan 1 108 sn, Ajan 2 68 sn; 3 dk 3 sn sonra Ajan 3 durdu |
| İzin isteme davranışı | `onay_modu: sor` ile izin soruldu (kayıtta 9 karar: 8 onay, 1 ret; reddedilen komut test çalıştırmaydı) | `onay_modu: sor` olduğu hâlde izin sorulmadı; kabuk komutları ve dosya düzenleme doğrudan çalıştı |
| Geri gönderme sayısı | 0 | 0 |
| Ajan 3 kararı | `onay` (240 sipariş, 0 ihlal) | Karar yok: `Free usage limit reached` (429) |
| Çıktı farkları | 27 Aralık koşusu (USD 51,5492 / EUR 55,1722): uyarlanmış toplam 11.547.658,75 TL, maks. kur değişimi %1,4 | Ajan 2: uyarlanmış toplam 11.537.164,23 TL, maks. kur değişimi %1,6 (29 Aralık verisi: USD 51,6504 / EUR 55,1721; fark veri gününden) |
| Oturum kaydı | `runs/kosu-20261227_195250/oturum.jsonl` (yerel yollar maskelendi) | `runs/kosu-20261229_133713/oturum.jsonl` (yerel yollar maskelendi) |

Süre, izin, geri gönderme, karar ve maliyet bilgileri `runs/` altındaki kayıtlardan alındı. Sürüm ve kurulum bilgileri terminal çıktısındandır.
