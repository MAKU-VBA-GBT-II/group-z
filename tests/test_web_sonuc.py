"""Web GUI sonuç bölümü testleri (src/arayuz.py: sonuc_oku).

Sonuç bölümü yalnızca koşunun ürettiği gerçek dosyaları okur;
dosya eksik/bozuksa "veri yok" döner, sahte değer üretilmez.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
if str(KOK) not in sys.path:
    sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "src"))

import arayuz  # noqa: E402


def _yaz(klasor: Path, ad: str, veri) -> None:
    klasor.mkdir(parents=True, exist_ok=True)
    if isinstance(veri, str):
        (klasor / ad).write_text(veri, encoding="utf-8")
    else:
        (klasor / ad).write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")


def test_sonuc_oku_gercek_dosyalardan(tmp_path):
    run = tmp_path / "runs" / "oturum-test"
    _yaz(run, "ajan1.json", {
        "zaman": "2026-12-24T10:00:00+03:00",
        "icerik": {
            "kurlar": [{"para_birimi": "USD", "alis": 51.0, "satis": 51.5, "tarih": "2026-12-24"}],
            "emtialar": [{"emtia_adi": "Bakır", "birim_fiyat_usd": 5.4, "birim": "USD/Lbs"}],
            "liman_duyurulari": [{"liman_adi": "Mersin", "durum": "Normal"}],
        },
    })
    _yaz(run, "ajan2.json", {
        "icerik": {
            "ozet": {
                "toplam_baz_maliyet_tl": 1000.0,
                "toplam_uyarlanmis_maliyet_tl": 1100.0,
                "doviz_maruziyet_orani": 0.35,
            },
            "tedarik_plani": [
                {"onerilen_tedarikci": "T1"},
                {"onerilen_tedarikci": "T1"},
                {"onerilen_tedarikci": "T2"},
            ],
        },
    })
    _yaz(run, "ajan3.json", {"durum": "onay"})
    _yaz(run, "ajan3_raporu.md", "# Yönetici Raporu\nİçerik")

    sonuc = arayuz.sonuc_oku(tmp_path)

    assert sonuc["ajan1"]["kurlar"][0]["alis"] == 51.0
    assert sonuc["ajan1"]["emtialar"][0]["emtia_adi"] == "Bakır"
    assert sonuc["ajan1"]["limanlar"][0]["durum"] == "Normal"
    assert sonuc["ajan2"]["toplam_baz_maliyet_tl"] == 1000.0
    assert sonuc["ajan2"]["fark_tl"] == 100.0
    assert sonuc["ajan2"]["tedarikci_sayilari"] == {"T1": 2, "T2": 1}
    assert sonuc["ajan3"]["durum"] == "onay"
    assert "Yönetici Raporu" in sonuc["ajan3"]["rapor"]


def test_sonuc_oku_red_durumu_ve_rapor_yok(tmp_path):
    run = tmp_path / "runs" / "oturum-red"
    _yaz(run, "ajan3.json", {
        "durum": "red",
        "gerekce": "Eşik aşıldı",
        "sorunlu_alanlar": [{"alan": "kur_degisim_yuzde"}],
    })

    sonuc = arayuz.sonuc_oku(tmp_path)

    assert sonuc["ajan3"]["durum"] == "red"
    assert sonuc["ajan3"]["gerekce"] == "Eşik aşıldı"
    assert sonuc["ajan3"]["rapor"] is None
    assert sonuc["ajan1"] == "veri yok"
    assert sonuc["ajan2"] == "veri yok"


def test_sonuc_oku_dosya_yoksa_veri_yok(tmp_path):
    # runs dizini bile yok
    sonuc = arayuz.sonuc_oku(tmp_path)
    assert sonuc == {"ajan1": "veri yok", "ajan2": "veri yok", "ajan3": "veri yok"}

    # runs var ama koşu klasörü boş
    (tmp_path / "runs" / "oturum-bos").mkdir(parents=True)
    sonuc = arayuz.sonuc_oku(tmp_path)
    assert sonuc == {"ajan1": "veri yok", "ajan2": "veri yok", "ajan3": "veri yok"}

    # Bozuk JSON da "veri yok" olmalı (sahte değer değil)
    _yaz(tmp_path / "runs" / "oturum-bos", "ajan1.json", "{bad")
    sonuc = arayuz.sonuc_oku(tmp_path)
    assert sonuc["ajan1"] == "veri yok"


def test_snapshot_sonuc_alani(tmp_path):
    app = arayuz.WebGuiApplication(tmp_path, sys.executable)
    try:
        snap = app.snapshot()
        assert snap["sonuc"] == {"ajan1": "veri yok", "ajan2": "veri yok", "ajan3": "veri yok"}
    finally:
        app.close()


def test_sonuc_oku_ajan1_fiyat_alanlari_ve_eksik_meta(tmp_path):
    run = tmp_path / "runs" / "oturum-ajan1-meta"
    _yaz(run, "ajan1.json", {
        "icerik": {
            "emtialar": [
                {"emtia_adi": "Birincil", "birim_fiyat": 5.4},
                {"emtia_adi": "Ikinci", "birim_fiyat_usd": 600.0},
                {"emtia_adi": "Eksik"},
            ],
            "liman_duyurulari": [{"liman_adi": "Eksik Liman", "durum": "Normal"}],
        },
    })

    sonuc = arayuz.sonuc_oku(tmp_path)

    assert sonuc["ajan1"]["emtialar"][0]["birim_fiyat"] == 5.4
    assert sonuc["ajan1"]["emtialar"][1]["birim_fiyat_usd"] == 600.0
    assert "kaynak" not in sonuc["ajan1"]["emtialar"][2]
    assert "zaman" not in sonuc["ajan1"]["limanlar"][0]


def test_ajan1_kaynak_zaman_ve_fiyat_fallback_html():
    html = arayuz.render_index()

    assert '["birim_fiyat", "birim_fiyat_usd"]' in html
    assert '["uretim_zamani", "zaman", "tarih"]' in html
    assert '["kaynak"]' in html
    assert "kaynakZaman(kayit, a1.zaman)" in html
    assert "emtiaFiyati(kayit)" in html
    assert 'return fallback !== undefined && fallback !== null && fallback !== "" ? fallback : "veri yok";' in html
    assert "li.textContent = s;" in html
    assert "innerHTML" not in html
