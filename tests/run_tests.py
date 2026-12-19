import json
import subprocess
import sys
import shutil
from pathlib import Path

def test_ajan3_cross_validation_failure(tmp_path):
    print("Running test_ajan3_cross_validation_failure...")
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
    
    ajan2_path.write_text(json.dumps({
        "mesaj_id": "msg-a2-test",
        "gonderen": "ajan2",
        "durum": "onay",
        "icerik": {
            "ozet": {
                "toplam_baz_maliyet_tl": 1000.0,
                "referans_kur_usd_try": 40.0,
                "referans_kur_eur_try": 42.0
            },
            "tedarik_plani": []
        }
    }), encoding="utf-8")
    
    csv_path.write_text("siparis_id,toplam_tutar_tl\nSIP-001,1000.0", encoding="utf-8")
    
    cmd = [
        "python", "src/ajan3_denetim.py",
        "--girdi", str(ajan2_path),
        "--ajan1", str(ajan1_path),
        "--siparisler", str(csv_path),
        "--cikti", str(output_path)
    ]
    
    subprocess.run(cmd, capture_output=True, text=True)
    
    assert output_path.exists()
    output_data = json.loads(output_path.read_text(encoding="utf-8"))
    assert output_data["durum"] == "red"
    assert "Çapraz doğrulama tutarsızlığı" in output_data["gerekce"]
    print("test_ajan3_cross_validation_failure passed!")

def test_ajan3_dynamic_tables(tmp_path):
    print("Running test_ajan3_dynamic_tables...")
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
    assert "icerik" in output_data
    assert "emtia_ozeti" in output_data["icerik"]
    print("test_ajan3_dynamic_tables passed!")

if __name__ == "__main__":
    tmp = Path("tmp_test")
    if tmp.exists(): shutil.rmtree(tmp)
    tmp.mkdir()
    try:
        test_ajan3_cross_validation_failure(tmp)
        test_ajan3_dynamic_tables(tmp)
        print("All tests passed successfully!")
    finally:
        shutil.rmtree(tmp)
