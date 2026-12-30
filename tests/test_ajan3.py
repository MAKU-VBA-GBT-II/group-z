import json
import pytest
import subprocess
from pathlib import Path

def test_ajan3_cross_validation_failure(tmp_path):
    # Setup: Create inconsistent Ajan 2, Ajan 1 and CSV files
    ajan1_path = tmp_path / "ajan1.json"
    ajan2_path = tmp_path / "ajan2.json"
    csv_path = tmp_path / "siparisler.csv"
    output_path = tmp_path / "output.json"
    
    ajan1_path.write_text(json.dumps({
        "icerik": {
            "ozet": {
                "referans_kur_usd_try": 35.0,
                "referans_kur_eur_try": 37.0
            }
        }
    }), encoding="utf-8")
    
    # Ajan 2 reports DIFFERENT rates
    ajan2_path.write_text(json.dumps({
        "mesaj_id": "msg-a2-test",
        "gonderen": "ajan2",
        "durum": "onay",
        "icerik": {
            "ozet": {
                "toplam_baz_maliyet_tl": 1000.0,
                "referans_kur_usd_try": 40.0, # Tutarsız
                "referans_kur_eur_try": 42.0  # Tutarsız
            },
            "tedarik_plani": []
        }
    }), encoding="utf-8")
    
    csv_path.write_text("siparis_id,toplam_tutar_tl\nSIP-001,1000.0", encoding="utf-8")
    
    # Run ajan3_denetim.py
    cmd = [
        "python", "src/ajan3_denetim.py",
        "--girdi", str(ajan2_path),
        "--ajan1", str(ajan1_path),
        "--siparisler", str(csv_path),
        "--cikti", str(output_path)
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    # Validate: Should be REJECTED
    assert output_path.exists()
    output_data = json.loads(output_path.read_text(encoding="utf-8"))
    assert output_data["durum"] == "red"
    assert "Çapraz doğrulama tutarsızlığı" in output_data["gerekce"]
    assert any(s["alan"] == "referans_kur_usd_try" for s in output_data["sorunlu_alanlar"])
    assert output_data["hedef_ajan"] == "ajan2"

def test_ajan3_dynamic_tables(tmp_path):
    # Setup: Valid files with multiple orders to check table calculation
    ajan2_path = tmp_path / "ajan2.json"
    output_path = tmp_path / "output.json"
    rapor_path = tmp_path / "rapor.md"
    
    ajan2_path.write_text(json.dumps({
        "mesaj_id": "msg-a2-test-dynamic",
        "gonderen": "ajan2",
        "durum": "onay",
        "icerik": {
            "ozet": {"toplam_baz_maliyet_tl": 1000.0},
            "tedarik_plani": [
                {"siparis_id": "S1", "ilgili_emtia": "Çelik", "onerilen_tedarikci": "T1", "toplam_tutar_tl": 600.0},
                {"siparis_id": "S2", "ilgili_emtia": "Bakır", "onerilen_tedarikci": "T2", "toplam_tutar_tl": 400.0}
            ]
        }
    }), encoding="utf-8")
    
    cmd = [
        "python", "src/ajan3_denetim.py",
        "--girdi", str(ajan2_path),
        "--cikti", str(output_path),
        "--rapor", str(rapor_path)
    ]
    
    subprocess.run(cmd, check=True)
    
    output_data = json.loads(output_path.read_text(encoding="utf-8"))
    assert output_data["durum"] == "onay"
    # Rename check: icerik instead of sonuc
    assert "icerik" in output_data
    assert "emtia_ozeti" in output_data["icerik"]
    
    # Check table content
    emtia_ozeti = output_data["icerik"]["emtia_ozeti"]
    assert any(e["emtia"] == "Çelik" and e["pay_yuzde"] == 60.0 for e in emtia_ozeti)
    assert any(e["emtia"] == "Bakır" and e["pay_yuzde"] == 40.0 for e in emtia_ozeti)
    
    # Check report content
    rapor_content = rapor_path.read_text(encoding="utf-8")
    assert "| Çelik | 600.00 | %60.0 |" in rapor_content
    assert "Raporlama Zamanı:" in rapor_content


def test_ajan3_icerik_kurlar_onay(tmp_path):
    ajan1_path = tmp_path / "ajan1.json"
    (tmp_path / "siparisler.csv").write_text('siparis_id,siparis_tarihi,tedarikci,urun_kategorisi,depo_bolgesi,miktar,birim_fiyat_tl,toplam_tutar_tl,teslim_suresi_gun,teslimat_durumu' + "\n", encoding="utf-8")
    ajan2_path = tmp_path / "ajan2.json"
    output_path = tmp_path / "output.json"
    rapor_path = tmp_path / "rapor.md"

    ajan1_path.write_text(json.dumps({
        "mesaj_id": "msg-a1-test",
        "gonderen": "ajan1",
        "alici": "ajan2",
        "asama": "toplama",
        "durum": "kabul",
        "icerik": {
            "kurlar": [
                {"para_birimi": "USD", "satis": 35.0},
                {"para_birimi": "EUR", "satis": 38.0}
            ]
        }
    }), encoding="utf-8")

    ajan2_path.write_text(json.dumps({
        "mesaj_id": "msg-a2-test",
        "gonderen": "ajan2",
        "alici": "ajan3",
        "asama": "analiz",
        "durum": "kabul",
        "icerik": {
            "ozet": {
                "referans_kur_usd_try": 35.0,
                "referans_kur_eur_try": 38.0,
                "toplam_baz_maliyet_tl": 0.0
            },
            "tedarik_plani": []
        }
    }), encoding="utf-8")

    cmd = [
        "python", "src/ajan3_denetim.py",
        "--girdi", str(ajan2_path),
        "--ajan1", str(ajan1_path),
        "--siparisler", str(tmp_path / "siparisler.csv"),
        "--cikti", str(output_path),
        "--rapor", str(rapor_path),
    ]
    subprocess.run(cmd, check=True)
    output_data = json.loads(output_path.read_text(encoding="utf-8"))
    assert output_data["durum"] == "onay"

def test_ajan3_liman_aksamasi_onay_uyari(tmp_path):
    import json, subprocess, sys
    ajan1_path = tmp_path / "ajan1.json"
    ajan2_path = tmp_path / "ajan2.json"
    output_path = tmp_path / "output.json"
    rapor_path = tmp_path / "rapor.md"

    ajan1_path.write_text(
        json.dumps({
            "mesaj_id": "msg-a1-test",
            "gonderen": "ajan1",
            "alici": "ajan2",
            "asama": "toplama",
            "durum": "kabul",
            "icerik": {"kurlar": []}
        }),
        encoding="utf-8",
    )
    ajan2_path.write_text(
        json.dumps({
            "mesaj_id": "msg-a2-liman",
            "gonderen": "ajan2",
            "alici": "ajan3",
            "asama": "analiz",
            "durum": "kabul",
            "icerik": {
                "ozet": {
                    "toplam_baz_maliyet_tl": 1000.0,
                    "toplam_uyarlanmis_maliyet_tl": 1000.0,
                    "doviz_maruziyet_orani": 0.5
                },
                "tedarik_plani": [
                    {
                        "siparis_id": "S-LIMAN-1",
                        "ilgili_emtia": "Celik",
                        "onerilen_tedarikci": "T1",
                        "toplam_tutar_tl": 1000.0,
                        "liman_aksama_riski": 2.0
                    }
                ]
            }
        }),
        encoding="utf-8",
    )

    subprocess.run(
        [
            sys.executable,
            "src/ajan3_denetim.py",
            "--girdi",
            str(ajan2_path),
            "--cikti",
            str(output_path),
            "--rapor",
            str(rapor_path),
        ],
        check=True,
    )
    data = json.loads(output_path.read_text(encoding="utf-8"))
    assert data["durum"] == "onay"
    assert len(data["icerik"].get("uyarilar", [])) >= 1
    assert data["icerik"]["uyarilar"][0]["siparis_no"] == "S-LIMAN-1"
    rapor = rapor_path.read_text(encoding="utf-8")
    assert "## Risk Uyarilari" in rapor

def test_ajan3_liman_aksamasi_dogru_plan_onay_uyari(tmp_path):
    import json, subprocess, sys
    girdi = tmp_path / "girdi.json"
    cikti = tmp_path / "cikti.json"
    rapor = tmp_path / "rapor.md"
    girdi.write_text(json.dumps({
        "mesaj_id": "m-liman",
        "gonderen": "ajan2",
        "alici": "ajan3",
        "asama": "analiz",
        "durum": "kabul",
        "icerik": {
            "ozet": {"toplam_baz_maliyet_tl": 1000.0, "toplam_uyarlanmis_maliyet_tl": 1000.0, "doviz_maruziyet_orani": 0.4},
            "tedarik_plani": [{"siparis_id": "S-1", "ilgili_emtia": "Celik", "onerilen_tedarikci": "T1", "toplam_tutar_tl": 1000.0, "liman_aksama_riski": 2.0}]
        }
    }), encoding="utf-8")
    subprocess.run([sys.executable, "src/ajan3_denetim.py", "--girdi", str(girdi), "--cikti", str(cikti), "--rapor", str(rapor)], check=True)
    data = json.loads(cikti.read_text(encoding="utf-8"))
    assert data["durum"] == "onay"
    assert data["icerik"]["risk_durumu"] in {"dusuk", "orta", "yuksek"}
    u = data["icerik"]["uyarilar"][0]
    for k in ("siparis_no", "neden", "etki_tl", "oneri"):
        assert k in u

def test_ajan3_yanlis_hesap_plan_red_uyari(tmp_path):
    import json, subprocess, sys
    girdi = tmp_path / "girdi.json"
    cikti = tmp_path / "cikti.json"
    rapor = tmp_path / "rapor.md"
    girdi.write_text(json.dumps({
        "mesaj_id": "m-hesap",
        "gonderen": "ajan2",
        "alici": "ajan3",
        "asama": "analiz",
        "durum": "kabul",
        "icerik": {
            "ozet": {"toplam_baz_maliyet_tl": 1000.0, "toplam_uyarlanmis_maliyet_tl": 99999.0, "doviz_maruziyet_orani": 0.2},
            "tedarik_plani": [{"siparis_id": "S-2", "ilgili_emtia": "Bakir", "onerilen_tedarikci": "T2", "toplam_tutar_tl": 1000.0, "liman_aksama_riski": 0.1}]
        }
    }), encoding="utf-8")
    subprocess.run([sys.executable, "src/ajan3_denetim.py", "--girdi", str(girdi), "--cikti", str(cikti), "--rapor", str(rapor)], check=True)
    data = json.loads(cikti.read_text(encoding="utf-8"))
    assert data["durum"] == "red"
    assert (data.get("gerekce") or data.get("sorunlu_alanlar") or data.get("icerik", {}).get("uyarilar") or data.get("icerik", {}).get("ihlal_listesi") or data.get("icerik", {}).get("ihlaller"))
def _run_ajan3_cli(tmp_path, payload, name="case"):
    import json
    import subprocess
    import sys

    girdi = tmp_path / f"{name}_girdi.json"
    cikti = tmp_path / f"{name}_cikti.json"
    rapor = tmp_path / f"{name}_rapor.md"
    girdi.write_text(json.dumps(payload), encoding="utf-8")
    subprocess.run(
        [sys.executable, "src/ajan3_denetim.py", "--girdi", str(girdi), "--cikti", str(cikti), "--rapor", str(rapor)],
        check=True,
    )
    return json.loads(cikti.read_text(encoding="utf-8"))


def test_ajan3_106_red_satir_toplam_uyusmazligi(tmp_path):
    payload = {
        "mesaj_id": "m-1tl",
        "gonderen": "ajan2",
        "alici": "ajan3",
        "asama": "analiz",
        "durum": "kabul",
        "icerik": {
            "ozet": {"toplam_baz_maliyet_tl": 1.0, "toplam_uyarlanmis_maliyet_tl": 1.0, "doviz_maruziyet_orani": 0.0},
            "tedarik_plani": [{"siparis_id": "S-1", "ilgili_emtia": "Bakir", "onerilen_tedarikci": "T1", "toplam_tutar_tl": 1000.0, "liman_aksama_riski": 0.1}],
        },
    }
    data = _run_ajan3_cli(tmp_path, payload, "red_1tl")
    assert data["durum"] == "red"


def test_ajan3_106_red_ikinci_senaryo_red(tmp_path):
    payload = {
        "mesaj_id": "m-red-2",
        "gonderen": "ajan2",
        "alici": "ajan3",
        "asama": "analiz",
        "durum": "kabul",
        "icerik": {
            "ozet": {"toplam_baz_maliyet_tl": 1000.0, "toplam_uyarlanmis_maliyet_tl": 99999.0, "doviz_maruziyet_orani": 0.0},
            "tedarik_plani": [{"siparis_id": "S-2", "ilgili_emtia": "Bakir", "onerilen_tedarikci": "T2", "toplam_tutar_tl": 1000.0, "liman_aksama_riski": 0.1}],
        },
    }
    data = _run_ajan3_cli(tmp_path, payload, "red_2")
    assert data["durum"] == "red"


def test_ajan3_106_red_ucuncu_senaryo(tmp_path):
    payload = {
        "mesaj_id": "m-red-3",
        "gonderen": "ajan2",
        "alici": "ajan3",
        "asama": "analiz",
        "durum": "kabul",
        "icerik": {
            "ozet": {"toplam_baz_maliyet_tl": 500.0, "toplam_uyarlanmis_maliyet_tl": 500.0, "doviz_maruziyet_orani": 0.0},
            "tedarik_plani": [{"siparis_id": "S-3", "ilgili_emtia": "Bakir", "onerilen_tedarikci": "T3", "toplam_tutar_tl": 1200.0, "liman_aksama_riski": 0.1}],
        },
    }
    data = _run_ajan3_cli(tmp_path, payload, "red_3")
    assert data["durum"] == "red"


def test_ajan3_106_dogru_plan_onay(tmp_path):
    payload = {
        "mesaj_id": "m-onay",
        "gonderen": "ajan2",
        "alici": "ajan3",
        "asama": "analiz",
        "durum": "kabul",
        "icerik": {
            "ozet": {"toplam_baz_maliyet_tl": 1000.0, "toplam_uyarlanmis_maliyet_tl": 1000.0, "doviz_maruziyet_orani": 0.0},
            "tedarik_plani": [{"siparis_id": "S-4", "ilgili_emtia": "Bakir", "onerilen_tedarikci": "T4", "toplam_tutar_tl": 1000.0, "liman_aksama_riski": 0.1}],
        },
    }
    data = _run_ajan3_cli(tmp_path, payload, "onay")
    assert data["durum"] == "onay"


def test_ajan3_106_baz_farkli_uyarlanmis_onay(tmp_path):
    import json, subprocess, sys
    girdi = tmp_path / "girdi.json"
    cikti = tmp_path / "cikti.json"
    rapor = tmp_path / "rapor.md"
    girdi.write_text(json.dumps({
        "mesaj_id": "m-baz-uyarlanmis-ok",
        "gonderen": "ajan2",
        "alici": "ajan3",
        "asama": "analiz",
        "durum": "kabul",
        "icerik": {
            "ozet": {
                "toplam_baz_maliyet_tl": 1000.0,
                "toplam_uyarlanmis_maliyet_tl": 1250.0,
                "doviz_maruziyet_orani": 0.2,
            },
            "tedarik_plani": [
                {
                    "siparis_id": "S-10",
                    "ilgili_emtia": "Bakir",
                    "onerilen_tedarikci": "T1",
                    "toplam_tutar_tl": 1000.0,
                    "liman_aksama_riski": 0.1,
                }
            ],
        },
    }), encoding="utf-8")
    subprocess.run([
        sys.executable, "src/ajan3_denetim.py",
        "--girdi", str(girdi), "--cikti", str(cikti), "--rapor", str(rapor)
    ], check=True)
    data = json.loads(cikti.read_text(encoding="utf-8"))
    assert data["durum"] == "onay"
