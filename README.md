# Tedarik — Grup Z

VBA II (Veri Bilimi ve Analitik) dersi kapsamındaki **veri şirketi ve çok ajanlı yapay zekâ simülasyonu** çalışma deposu.

## Şirket

| Alan | Değer |
|---|---|
| Şirket adı | Grup Z Tedarik A.Ş. |
| Sektör | Tedarik ve Satın Alma Yönetimi |
| Teknoloji kararı | Python 3 · pandas · Playwright · ACP (Agent Client Protocol) |

---

## Görev 3: Çok Ajanlı Tedarik ve Piyasa Riski Değerlendirme Sistemi

- **Güncel Veri Sözlüğü:** [`docs/veri-sozlugu.md`](docs/veri-sozlugu.md)
- **Simülasyon Betiği:** [`src/veri_uret.py`](src/veri_uret.py)
- **Örnek Sentetik Veri:** [`data/tedarik_siparisleri.csv`](data/tedarik_siparisleri.csv)
- **Örnek Yapılandırma:** [`config.example.json`](config.example.json)

### Görev 3 Rol ve Abonelik Dağılımı

| Üye | Rol | GitHub | Abonelik | Sorumluluk |
|---|---|---|---|---|
| **İrem Deneri** | **Çekirdek / Arayüz / PM** | `irem-deneri` | Mistral Vibe | ACP orkestrasyonu, ajan protokolü, arayüz ve loglama |
| **Ceren Gözel** | **Ajan 1** | `cerengzell` | Mistral Vibe | Açık web veri madenciliği, Playwright tarayıcı otomasyonu |
| **Serra Erdem** | **Ajan 2** | `serraerdem22-droid` | Claude Pro (Claude Code) | Şirket içi veri ile dış piyasa verisi birleştirme, tedarik maliyet optimizasyonu |
| **Baki Korkmaz** | **Ajan 3** | `bakikorkmaz` | ChatGPT Plus (Codex) | Risk denetimi, fiyat/kur sıçrama kontrolü, geri gönderme ve nihai raporlama |

---

## Klasör Yapısı

| Yol | Amaç |
|---|---|
| `src/` | Kod: simülasyon, veri işleme, optimizasyon ve analiz betikleri |
| `data/` | Üretilen veri dosyaları (`.csv`, `.json`) |
| `visuals/` | Dışa aktarılmış grafikler (`.png`) |
| `docs/` | `veri-sozlugu.md`, `requirements.md` |
| `tests/` | `test-cases.md`, `test-log.md` |
| `reports/` | Haftalık sprint raporları (`report-wXX.md`) |
| `skills/` | Ajan skill tanımları (`SKILL.md`) |

---

## Çekirdek ve Arayüz

`src/cekirdek.py`, ayarlardan seçilen Zed ACP uyumlu yapay zekâ aracını (JSON-RPC 2.0 over stdio) alt süreç olarak başlatan istemcidir. `initialize → session/new → session/prompt` akışını yürütür, ajanın `session/update` akışını canlı gösterir, gelen `session/request_permission` izin isteklerini onay moduna göre yanıtlar ve tüm oturumu `logs/` altına JSON olarak kaydeder.

### Kurulum

1. Python 3.10+ kurulu olmalı.
2. Mistral Vibe kurulumu:
   ```
   uv tool install mistral-vibe
   vibe --setup
   ```

### Çalıştırma

Varsayılan görevle (config.json içindeki `varsayilan_gorev`):

```
python src/cekirdek.py
```

Kendi isteminizle:

```
python src/cekirdek.py --is "kendi isteminiz"
```

### Aracı Değiştirme

`config.json` içindeki `varsayilan_ajan` değerini değiştirin: `claude`, `vibe`, `codex`, `gemini`. Tek seferlik geçiş için `--ajan` parametresi de kullanılabilir (örn. `python src/cekirdek.py --ajan claude`).

### İzin Kuralı

Ajan bir araç çalıştırmak istediğinde çekirdek terminalden onay ister (`[e/h]`). `--onay-modu otomatik` verilirse tüm izin istekleri otomatik onaylanır; onay kararı oturum kaydına işlenir.

### Oturum Kayıtları

Her çalıştırmanın tam kaydı (olaylar, izin kararları, araç çağrıları, yanıt özeti) `logs/` klasöründe `oturum_<ajan>_<zaman>.json` dosyasına yazılır.

---

## İnşa Haftası 2: Çok Ajanlı Zincir, Geri Gönderme ve Arayüz

`python src/cekirdek.py` artık varsayılan olarak **üç ajanlık zinciri** çalıştırır:
`Ajan 1 (web veri toplama) → Ajan 2 (birleştirme) → Ajan 3 (denetim)`. Eski tek ajan modu `--tek` bayrağıyla korunur.

### Hızlı Başlangıç (önerilen)

Repoyu indirdikten sonra Windows, macOS ve Linux'ta tek komutla kurup çalıştır:

```
git clone https://github.com/MAKU-VBA-GBT-II/group-z.git
cd group-z
python baslat.py            # veya: python3 baslat.py
```

`baslat.py` ilk çalıştırmada izole `.venv` oluşturur, `requirements.txt` bağımlılıklarını
ve Playwright Chromium tarayıcısını kurar; sonraki çalıştırmalarda kurulumu atlar.
Yalnızca kurulum ve ortam doğrulaması için: `python baslat.py --sadece-kur`.

Anahtarsız örnek ayar dosyası: `config.example.json` — 3 demo araç hazır tanımlıdır
(`vibe-acp`, `npx -y @agentclientprotocol/claude-agent-acp`,
`npx -y @agentclientprotocol/codex-acp`). Kendi ayarınız için bu dosyayı `config.json`
olarak kopyalayın.

Gerçek bir uçtan uca koşudan örnek çıktı zarfı: `runs/oturum-001/ajan1.json`.

### Kurulum

1. Python 3.10+ kurulu olmalı.
2. Seçtiğin Zed ACP aracı kurulu ve `PATH`'te olmalı (bkz. `config.json > ajanlar`).

### Çalıştırma

```
python src/cekirdek.py
```

Program başta iş metnini ve Zed ACP aracını sorar (boş geçerseniz `config.json` içindeki
`varsayilan_gorev` ve `varsayilan_arac` kullanılır). Parametreli:

```
python src/cekirdek.py --is "iş metni" --arac vibe --onay-modu otomatik
```

### Arayüzde ne var

1. **İş girişi ve araç seçimi** — başlangıçta iş metni + araç listesi (`config.json > arac_listesi`).
2. **Canlı ilerleme** — `[Ajan 2/3 | tur 1 | geri gönderme 0/2]` biçiminde durum satırı ve ajanın yanıt akışı.
3. **İzin onay ekranı** — ajan araç/komut çalıştırmak istediğinde araç adı, türü ve girdisi gösterilir; `[e/h]` ile onaylanır (`--onay-modu otomatik` hepsini onaylar).
4. **Sonuç ekranı** — son ajan çıktısı ve özeti ekrana yazılır.

### Web GUI

Web arayüzü: python baslat.py, tarayıcıda http://127.0.0.1:8765. Ekran görüntüsü: docs/web-gui.png.

### Zincir ve geri gönderme

- Zincir ayarı: `config.json > ajan_zinciri` (ajan adı, skill yolları, çıktı dosyası).
- Her koşu `runs/<oturum-id>/` klasörüne yazılır: `ajan1.json`, `ajan2.json`, `ajan3.json` ve tek birleşik kayıt **`oturum.jsonl`** (zaman damgası, ajan, ACP aracı, çağrılan komut/sayfa/betik, izin kararı, ara çıktılar — `C:\Users\<ad>` yolları, e-postalar ve token'lar maskelenir).
- Bir ajan `durum: "red"` zarfı üretirse çekirdek zarftaki `hedef_ajan`'ı gerekçe ve `sorunlu_alanlar` ile yeniden çalıştırır.
- Üst sınır: `config.json > max_geri_gonderme` (varsayılan 2). Sınır aşılırsa program **çökmeden durur**, son gerekçe ve zincirin son durumu gösterilir.
- Çıktı sözleşmeye (docs/mesaj-bicimi.md) uymazsa program hangi ajanın hangi alanı ihlal ettiğini açık hata mesajıyla bildirip durur.

### Birim testi

Sahte (stub) ACP ajanıyla zincir ve red döngüsü testleri (sahte kayıtlar yalnızca geçici dizine yazılır):

```
python tests/test_cekirdek.py
```

### Aracı Değiştirme

`config.json` içindeki `varsayilan_arac` değerini değiştirin veya başlangıç ekranından seçin: `vibe`, `claude`, `codex`, `gemini`.

Araç: Mistral Vibe (vibe-acp). Kod Claude (sohbet) ile üretildi.
## Ajan 1 - Tarayıcı Bağımlılıkları

- Kütüphane: playwright (playwright.sync_api.sync_playwright)
- Tarayıcı: ajan1_topla.py için Headless Microsoft Edge (channel="msedge"), yedek olarak Headless Chromium (headless=True). canli_veri.py (src/ajan1.py --canli) için Headless Chromium.
- Kurulum komutları:

pip install playwright
playwright install chromium
