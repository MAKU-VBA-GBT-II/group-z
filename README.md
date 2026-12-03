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

- **Proje Önerisi:** [`docs/oneri.md`](docs/oneri.md)
- **Güncel Veri Sözlüğü:** [`docs/veri-sozlugu.md`](docs/veri-sozlugu.md)
- **Simülasyon Betiği:** [`src/veri_uret.py`](src/veri_uret.py)
- **Örnek Sentetik Veri:** [`data/tedarik_siparisleri.csv`](data/tedarik_siparisleri.csv)
- **Örnek Yapılandırma:** [`data/ornek_konfigurasyon.json`](data/ornek_konfigurasyon.json)

### Görev 3 Rol ve Abonelik Dağılımı

| Üye | Rol | GitHub | Abonelik | Sorumluluk |
|---|---|---|---|---|
| **İrem Deneri** | **Çekirdek ve Arayüz (PM)** | `irem-deneri` | Mistral Vibe | ACP orkestrasyonu, ajan protokolü, arayüz ve loglama |
| **Baki Korkmaz** | **Ajan 1** | `bakikorkmaz` | ChatGPT Plus (Codex) | Açık web veri madenciliği, Playwright tarayıcı otomasyonu |
| **Ceren Gözel** | **Ajan 2** | `betulgzell` | Mistral Vibe | Şirket içi veri ile dış piyasa verisi birleştirme, tedarik maliyet optimizasyonu |
| **Serra Erdem** | **Ajan 3** | `serraerdem22-droid` | Claude Pro (Claude Code) | Risk denetimi, fiyat/kur sıçrama kontrolü, geri gönderme ve nihai raporlama |

---

## Klasör Yapısı

| Yol | Amaç |
|---|---|
| `src/` | Kod: simülasyon, veri işleme, optimizasyon ve analiz betikleri |
| `data/` | Üretilen veri dosyaları (`.csv`, `.json`) |
| `visuals/` | Dışa aktarılmış grafikler (`.png`) |
| `docs/` | `oneri.md`, `veri-sozlugu.md`, `requirements.md` |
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
python src/cekirdek.py "kendi isteminiz"
```

### Aracı Değiştirme

`config.json` içindeki `varsayilan_ajan` değerini değiştirin: `claude`, `vibe`, `codex`, `gemini`. Tek seferlik geçiş için `--ajan` parametresi de kullanılabilir (örn. `python src/cekirdek.py --ajan claude`).

### İzin Kuralı

Ajan bir araç çalıştırmak istediğinde çekirdek terminalden onay ister (`[e/h]`). `--onay-modu otomatik` verilirse tüm izin istekleri otomatik onaylanır; onay kararı oturum kaydına işlenir.

### Oturum Kayıtları

Her çalıştırmanın tam kaydı (olaylar, izin kararları, araç çağrıları, yanıt özeti) `logs/` klasöründe `oturum_<ajan>_<zaman>.json` dosyasına yazılır.

Araç: Mistral Vibe (vibe-acp). Kod Claude (sohbet) ile üretildi.
