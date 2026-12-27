# Çoklu araç denemesi (#88)

> TASLAK: opencode koşusu yarım kaldı, vibe koşusu henüz yapılmadı. "DOLDUR" yazan yerler gerçek koşulardan doldurulacak.

## Koşu adımları

1. `git pull`
2. OpenCode kur (Node.js gerekir): `npm install -g @opencode/cli`
3. Proje bağımlılıklarını kur: `python baslat.py --sadece-kur`
4. `.venv` ortamını etkinleştir (Windows: `.venv\Scripts\activate`, macOS/Linux: `source .venv/bin/activate`).
5. `python src/cekirdek.py` çalıştır. İş metnini boş bırak, araç olarak `opencode` seç.
6. Aynı adımı `vibe` ile tekrarla (kurulum: README).
7. Oluşan `runs/<oturum-id>/` klasörlerinde kişisel yol veya token olmadığını kontrol edip commit'le.

Not: Issue'da adı geçen Gemini CLI, 18 Haziran 2026'dan beri ücretsiz kişisel hesaplara yanıt vermediği için OpenCode seçildi.

## Bulgular (27 Aralık 2026)

- opencode ile üç deneme de Ajan 3 aşamasında ücretsiz kullanım sınırına takıldı.
- Ajan 2 önceki koşuların çıktı ve kayıt dosyalarını da okudu ve `logs/ajan2-calisma.md` dosyasını düzenledi.
- Son denemede baz kurlar eskiydi (maks. kur değişimi %49,42); PR #111 bu kopyaya alınmamıştı.

## Karşılaştırma

| Ölçüt | vibe-acp | opencode acp |
|---|---|---|
| Sürüm / model | DOLDUR | OpenCode 2.6.7, ücretsiz katman (kayıtta model adı yok) |
| Kurulum | DOLDUR | Windows: Node.js 26.15.1, `npm install -g @opencode/cli`; `config.json` içine `opencode` ayarı |
| Toplam süre | DOLDUR | Tamamlanamadı. Ajan 1 yaklaşık 78 sn, Ajan 2 yaklaşık 58 sn; 2 dk 23 sn sonra Ajan 3 durdu |
| İzin isteme davranışı | DOLDUR | `onay_modu: sor` olduğu hâlde izin sorulmadı; kabuk komutları ve dosya düzenleme doğrudan çalıştı |
| Geri gönderme sayısı | DOLDUR | 0 |
| Ajan 3 kararı | DOLDUR | Karar yok: `Free usage limit reached` (429) |
| Çıktı farkları | DOLDUR (vibe koşusundan sonra) | DOLDUR (vibe koşusundan sonra) |
| Oturum kaydı | DOLDUR | `runs/kosu-20261227_193349/oturum.jsonl` (yerel yollar maskelendi) |
