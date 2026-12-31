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

def test_ajan3_yanlis_hesap_plan_red(tmp_path):
    import json, subprocess, sys
    girdi = tmp_path / "girdi.json"
    cikti = tmp_path / "cikti.json"
    rapor = tmp_path / "rapor.md"
    girdi.write_text(json.dumps({
        "mesaj_id": "m-yanlis-hesap",
        "gonderen": "ajan2",
        "alici": "ajan3",
        "asama": "analiz",
        "durum": "kabul",
        "icerik": {
            "ozet": {"toplam_baz_maliyet_tl": 1000.0, "toplam_uyarlanmis_maliyet_tl": 9999.0, "doviz_maruziyet_orani": 0.4},
            "tedarik_plani": [{"siparis_id": "S-1", "ilgili_emtia": "Celik", "onerilen_tedarikci": "T1", "toplam_tutar_tl": 1000.0, "liman_aksama_riski": 1.0}]
        }
    }), encoding="utf-8")
    subprocess.run([sys.executable, "src/ajan3_denetim.py", "--girdi", str(girdi), "--cikti", str(cikti), "--rapor", str(rapor)], check=True)
    data = json.loads(cikti.read_text(encoding="utf-8"))
    assert data["durum"] == "red"
    assert data["sorunlu_alanlar"][0]["alan"] == "icerik.ozet.toplam_uyarlanmis_maliyet_tl"


@pytest.mark.parametrize(
    "baz, uyarlanmis, durum",
    [(1000.0, 1100.0, "onay"), (1001.0, 1100.0, "red"), (1000.0, 1101.0, "red")],
)
def test_ajan3_106_toplamlar_satirlardan_dogrulanir(baz, uyarlanmis, durum):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
    from ajan3_denetim import denetim_calistir

    veri = {
        "mesaj_id": "m-106", "gonderen": "ajan2", "durum": "kabul",
        "icerik": {
            "ozet": {"toplam_baz_maliyet_tl": baz, "toplam_uyarlanmis_maliyet_tl": uyarlanmis,
                     "doviz_maruziyet_orani": 1.0},
            "tedarik_plani": [{"siparis_id": "S-1", "miktar": 10, "birim_fiyat_tl": 100.0,
                               "toplam_tutar_tl": 1100.0}],
        },
    }
    assert denetim_calistir(veri, "test")["durum"] == durum


def _yaz_106_girdi_ve_csv(tmp_path, csv_icerik, uyarlanmis_tutar=1100.0, a1_kayit=None):
    csv_path = tmp_path / "siparisler.csv"
    csv_path.write_text(csv_icerik, encoding="utf-8")
    a1_path = tmp_path / "ajan1.json"
    a1_payload = {
        "mesaj_id": "m-a1",
        "gonderen": "ajan1",
        "durum": "kabul",
        "icerik": {
            "kurlar": [
                {"para_birimi": "USD", "satis": 35.0},
                {"para_birimi": "EUR", "satis": 38.0},
            ],
            "kayitlar": a1_kayit or [],
        },
    }
    a1_path.write_text(__import__("json").dumps(a1_payload, ensure_ascii=False), encoding="utf-8")
    girdi_path = tmp_path / "girdi.json"
    girdi_payload = {
        "mesaj_id": "m-106",
        "gonderen": "ajan2",
        "durum": "kabul",
        "icerik": {
            "ozet": {
                "toplam_baz_maliyet_tl": 1000.0,
                "toplam_uyarlanmis_maliyet_tl": uyarlanmis_tutar,
                "doviz_maruziyet_orani": 1.0,
                "referans_kur_usd_try": 35.0,
                "referans_kur_eur_try": 38.0,
            },
            "tedarik_plani": [{"siparis_id": "S-1"}],
        },
    }
    girdi_path.write_text(__import__("json").dumps(girdi_payload, ensure_ascii=False), encoding="utf-8")
    return girdi_path, a1_path, csv_path


def test_ajan3_106_satir_bazli_uyarlanmis_fiyat_sapmasi_red(tmp_path):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
    from ajan3_denetim import capraz_dogrulama

    csv_icerik = (
        "siparis_id,miktar,birim_fiyat_tl,toplam_tutar_tl,urun_kategorisi,depo_bolgesi,para_birimi\n"
        "S-1,10,100.0,1000.0,bakir,mersin,TRY\n"
    )
    girdi_path, a1_path, csv_path = _yaz_106_girdi_ve_csv(tmp_path, csv_icerik, uyarlanmis_tutar=5000.0)
    ok, zarf = capraz_dogrulama(str(girdi_path), str(a1_path), str(csv_path))
    assert ok is False
    zarf_metin = str(zarf).upper()
    assert zarf.get("durum", zarf.get("karar", zarf.get("icerik", {}).get("karar", "RED"))).upper() in {"RED", "RET", "HATA"} or "RED" in zarf_metin


def test_ajan3_106_eksik_csv_girdisi_red(tmp_path):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
    from ajan3_denetim import capraz_dogrulama

    csv_icerik = (
        "siparis_id,miktar,birim_fiyat_tl,toplam_tutar_tl,urun_kategorisi,depo_bolgesi,para_birimi\n"
        "S-1,,100.0,1000.0,bakir,mersin,TRY\n"
    )
    girdi_path, a1_path, csv_path = _yaz_106_girdi_ve_csv(tmp_path, csv_icerik, uyarlanmis_tutar=1000.0)
    ok, zarf = capraz_dogrulama(str(girdi_path), str(a1_path), str(csv_path))
    assert ok is False
    zarf_metin = str(zarf).upper()
    assert zarf.get("durum", zarf.get("karar", zarf.get("icerik", {}).get("karar", "RED"))).upper() in {"RED", "RET", "HATA"} or "RED" in zarf_metin


def test_ajan3_106_emtia_liman_para_birimi_uyusmazligi_red(tmp_path):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
    from ajan3_denetim import capraz_dogrulama

    csv_icerik = (
        "siparis_id,miktar,birim_fiyat_tl,toplam_tutar_tl,urun_kategorisi,depo_bolgesi,para_birimi\n"
        "S-1,10,100.0,1000.0,aluminyum,izmir,USD\n"
    )
    a1_kayit = [{"siparis_id": "S-1", "urun_kategorisi": "bakir", "depo_bolgesi": "mersin", "para_birimi": "TRY"}]
    girdi_path, a1_path, csv_path = _yaz_106_girdi_ve_csv(tmp_path, csv_icerik, uyarlanmis_tutar=1000.0, a1_kayit=a1_kayit)
    ok, zarf = capraz_dogrulama(str(girdi_path), str(a1_path), str(csv_path))
    assert ok is False
    zarf_metin = str(zarf).upper()
    assert zarf.get("durum", zarf.get("karar", zarf.get("icerik", {}).get("karar", "RED"))).upper() in {"RED", "RET", "HATA"} or "RED" in zarf_metin
