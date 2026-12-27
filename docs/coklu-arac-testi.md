# Çoklu araç denemesi (#88)

> TASLAK: opencode koşusu Ajan 3 aşamasında yarım kaldı; güncel kodla tekrarlanacak.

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
- vibe ile zincir güncel kodla uçtan uca tamamlandı. İki koşu farklı kod sürümünde yapıldığı için maliyet sonuçları doğrudan karşılaştırılamaz.
- vibe koşusunda Ajan 2 `logs/ajan2-calisma.md` dosyasını, Ajan 3 `reports/ajan3_onay_raporu.md` dosyasını da yazdı.

## Karşılaştırma

| Ölçüt | vibe-acp | opencode acp |
|---|---|---|
| Sürüm / model | vibe 3.2.9 (kayıtta model adı yok) | OpenCode 2.6.7, ücretsiz katman (kayıtta model adı yok) |
| Kurulum | Windows: `uv` kurulumu, `uv tool install mistral-vibe`, `vibe --setup` (tarayıcıdan Mistral hesabıyla giriş) | Windows: Node.js 26.15.1, `npm install -g @opencode/cli`; `config.json` içine `opencode` ayarı |
| Toplam süre | Tamamlandı: 4 dk 50 sn (izin bekleme süreleri dahil). Ajan 1 118 sn, Ajan 2 67 sn, Ajan 3 105 sn | Tamamlanamadı. Ajan 1 yaklaşık 78 sn, Ajan 2 yaklaşık 58 sn; 2 dk 23 sn sonra Ajan 3 durdu |
| İzin isteme davranışı | `onay_modu: sor` ile izin soruldu (kayıtta 9 karar: 8 onay, 1 ret; reddedilen komut test çalıştırmaydı) | `onay_modu: sor` olduğu hâlde izin sorulmadı; kabuk komutları ve dosya düzenleme doğrudan çalıştı |
| Geri gönderme sayısı | 0 | 0 |
| Ajan 3 kararı | `onay` (240 sipariş, 0 ihlal) | Karar yok: `Free usage limit reached` (429) |
| Çıktı farkları | Kurlar aynı (USD 51,5492 / EUR 55,1722). Uyarlanmış toplam 11.547.658,75 TL, maks. kur değişimi %1,4 | Eski baz kurlarla: uyarlanmış toplam 15.171.196,38 TL, maks. kur değişimi %49,42 (fark araçtan değil, kod sürümünden) |
| Oturum kaydı | `runs/kosu-20261227_195250/oturum.jsonl` (yerel yollar maskelendi) | `runs/kosu-20261227_193349/oturum.jsonl` (yerel yollar maskelendi) |
