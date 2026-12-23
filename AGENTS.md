# AGENTS.md — Skill Envanteri (Grup Z)

Bu dosya, depodaki skill'lerin envanteridir: hangi skill nerede, ne işe yarar, nasıl kullanılır. Skill'ler eklendikçe güncellenir. Ajan araçları (Codex, Claude Code vb.) bu dosyayı otomatik okur.

## Proje
- Grup: Z
- Sektör: Tedarik
- Görev 1: Sektörde Mini Veri Hattı (BE → DQ → FE → DQ → PM)
- Teslim zinciri: her devir, ilgili Issue'ya yorumla kanıtlanır.

## Skill'ler

| Skill | Yol | Sahibi | Ne işe yarar | Nasıl kullanılır |
|-------|-----|--------|--------------|------------------|
| pm-rapor | skills/pm-rapor/SKILL.md | İrem Deneri (PM) | Issue ve devir yorumlarından haftalık sprint raporunu üretir (reports/report-w04.md) | Ajana: "skills/pm-rapor/SKILL.md talimatını izleyerek raporu üret" |
| be-veri | skills/be-veri/SKILL.md | Ceren Gözel (BE) | Sabit tohumla tedarik verisini üretir (data/tedarik_siparisleri.csv, 240 satır, 10 alan) | `python src/veri_uret.py` |
| dq-analiz | skills/dq-analiz/SKILL.md | Serra Erdem (DQ) | Veriden 6 metrik hesaplar, yorum + 3 gözlem + 1 öneri yazar (docs/analiz-g1.md) | `python src/analiz_g1.py` |
| fe-gorsel | skills/fe-gorsel/SKILL.md | Baki Korkmaz (FE) | Hazır: CSV'den zaman serisi ve kırılım grafikleri üretir (visuals/) | `python src/grafik_uret.py` |
| dq-test | skills/dq-test/SKILL.md | Serra Erdem (DQ) | Veri için test senaryoları yazar (tests/test-cases.md); sonuçlar Hafta 4'te tests/test-log.md'ye işlenir | Skill adımlarını izle |
| ajan1-alma | skills/ajan1-alma/SKILL.md | Ceren Gözel (Ajan 1) | TCMB kur, Trading Economics emtia ve Denizcilik GM liman verisini robots.txt kontrolüyle (fail-closed) açık web'den toplar | `python src/ajan1_topla.py --oturum-id <oturum-id>` |
| ajan1-isleme | skills/ajan1-isleme/SKILL.md | Ceren Gözel (Ajan 1) | Toplanan ham veriyi temizler, şemaya göre eşler; Ajan 2/3 red zarfında sorunlu kaynakları yeniden toplar | `python src/ajan1_topla.py --red <red.json> --oturum-id <oturum-id>` |
| ajan1-teslim | skills/ajan1-teslim/SKILL.md | Ceren Gözel (Ajan 1) | Piyasa verisini docs/mesaj-bicimi.md zarfıyla runs/<oturum-id>/ajan1.json olarak Ajan 2'ye teslim eder | `python src/ajan1_topla.py --cikti runs/<oturum-id>/ajan1.json` |
| ajan2-alma | skills/ajan2-alma/SKILL.md | Serra Erdem (Ajan 2) | Ajan 1 piyasa verisini şema, kaynak ve tarih tazeliği açısından doğrular; hatalıysa gerekçeli red zarfı döndürür | `python src/ajan2_analiz.py --piyasa <ajan1.json> --siparisler <siparisler.csv>` |
| ajan2-isleme | skills/ajan2-isleme/SKILL.md | Serra Erdem (Ajan 2) | Kur, emtia ve liman verisini siparişlerle birleştirir, piyasa uyarlamalı maliyet ve tedarikçi önerisi hesaplar | `python src/ajan2_analiz.py --piyasa <ajan1.json> --siparisler <siparisler.csv>` |
| ajan2-teslim | skills/ajan2-teslim/SKILL.md | Serra Erdem (Ajan 2) | Tedarik planını onay JSON'u olarak Ajan 3'e teslim eder; her satırda kaynak ve zaman taşır | `python src/ajan2_analiz.py ... --cikti <cikti.json>` |
| ajan3-alma | skills/ajan3-alma/SKILL.md | Baki Korkmaz (Ajan 3) | Ajan 2 tedarik planını şema ve izlenebilirliğe (kaynak, üretim zamanı) göre doğrular; hatalıysa gerekçeli red zarfı döndürür | `python src/ajan3_denetim.py --girdi <plan.json>` |
| ajan3-isleme | skills/ajan3-isleme/SKILL.md | Baki Korkmaz (Ajan 3) | Kur sıçraması (%10), emtia sapması (%15) ve liman aksama kurallarını denetler; emtia ve tedarikçi özetlerini hesaplar | `python src/ajan3_denetim.py --girdi <plan.json>` |
| ajan3-teslim | skills/ajan3-teslim/SKILL.md | Baki Korkmaz (Ajan 3) | İhlal varsa gerekçeli red zarfı; yoksa onay JSON ve her sayı için kaynak/zaman damgalı Markdown raporu üretir | `python src/ajan3_denetim.py --girdi <plan.json> --cikti <cikti.json> --rapor <rapor.md>` |

## Ajan rol dağılımı (İnşa Haftası 2)

| Ajan | Sahibi | GitHub |
|---|---|---|
| Ajan 1 (web veri toplama) | Ceren Gözel | `cerengzell` |
| Ajan 2 (birleştirme) | Serra Erdem | `serraerdem22-droid` |
| Ajan 3 (denetim) | Baki Korkmaz | `bakikorkmaz` |

## Güncelleme kuralı
Yeni bir skill commit'lendiğinde ilgili satır güncellenir. Bu dosyadan PM sorumludur.
