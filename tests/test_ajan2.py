import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "src"))

from ajan2_analiz import calistir, piyasa_girdisini_dogrula, tedarik_planini_hesapla  # noqa: E402

AJAN1_YOL = KOK / "runs" / "oturum-001" / "ajan1.json"


def _ajan1_oku():
    if not AJAN1_YOL.exists():
        pytest.skip("runs/oturum-001/ajan1.json bulunamadı")
    return json.loads(AJAN1_YOL.read_text(encoding="utf-8"))


def test_onay_ajan1_zaman_alani():
    veri = _ajan1_oku()
    referans = datetime.fromisoformat(veri["zaman"])
    ok, _ = piyasa_girdisini_dogrula(veri, str(AJAN1_YOL), referans_zaman=referans)
    assert ok


def test_red_bayat_zaman():
    veri = _ajan1_oku()
    referans = datetime.fromisoformat(veri["zaman"])
    veri["zaman"] = "2026-01-01T00:00:00+03:00"
    ok, red = piyasa_girdisini_dogrula(veri, str(AJAN1_YOL), referans_zaman=referans)
    assert not ok
    assert red["durum"] == "red"
    assert red["alici"] == "ajan1"
    assert red["gerekce"]
    assert red["sorunlu_alanlar"]


SIPARIS_YOL = KOK / "data" / "siparisler_ajan2.csv"


def test_siparis_adlari_ajan1_ile_birebir_ayni():
    icerik = _ajan1_oku()["icerik"]
    df = pd.read_csv(SIPARIS_YOL, encoding="utf-8")
    assert set(df["ilgili_emtia"]) == {e["emtia_adi"] for e in icerik["emtialar"]}
    assert set(df["teslimat_limani"]) == {l["liman_adi"] for l in icerik["liman_duyurulari"]}
    assert set(df["para_birimi"]) == {"TRY", "USD", "EUR"}


def test_kur_emtia_ve_liman_maliyeti_degistiriyor():
    veri = _ajan1_oku()
    # Gerçek veride tüm limanlar normal; etkiyi görmek için bir liman riski yükseltilir.
    veri["icerik"]["liman_duyurulari"][0]["risk_katsayisi"] = 1.3
    liman = veri["icerik"]["liman_duyurulari"][0]["liman_adi"]
    df = pd.read_csv(SIPARIS_YOL, encoding="utf-8")
    icerik = tedarik_planini_hesapla(veri, df, "ajan1.json", "siparisler_ajan2.csv")["icerik"]
    plan = icerik["tedarik_plani"]

    assert any(s["kur_degisim_yuzde"] != 0 for s in plan)
    assert any(s["emtia_fiyat_sapma_yuzde"] != 0 for s in plan)
    etkilenen = [s for s in plan if s["teslimat_limani"] == liman]
    assert etkilenen
    assert all(s["liman_risk_katsayisi"] == 1.3 and s["liman_aksama_riski"] for s in etkilenen)
    assert icerik["ozet"]["toplam_uyarlanmis_maliyet_tl"] != icerik["ozet"]["toplam_baz_maliyet_tl"]


@pytest.mark.parametrize("sutun", ["para_birimi", "ilgili_emtia", "teslimat_limani"])
def test_eksik_sutun_acik_hata_verir(tmp_path, sutun):
    veri = _ajan1_oku()
    veri["zaman"] = datetime.now().astimezone().isoformat()
    piyasa = tmp_path / "ajan1.json"
    piyasa.write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
    siparis = tmp_path / "siparis.csv"
    pd.read_csv(SIPARIS_YOL).drop(columns=sutun).to_csv(siparis, index=False)
    with pytest.raises(ValueError, match=sutun):
        calistir(piyasa, siparis, tmp_path / "ajan2.json")


def test_baz_kur_disaridan_verilebilir():
    veri = _ajan1_oku()
    df = pd.read_csv(SIPARIS_YOL, encoding="utf-8")
    guncel = {k["para_birimi"]: k["satis"] for k in veri["icerik"]["kurlar"]}
    plan = tedarik_planini_hesapla(veri, df, "a", "s", baz_kurlar=guncel)["icerik"]["tedarik_plani"]
    assert all(s["kur_degisim_yuzde"] == 0 for s in plan)
    with pytest.raises(ValueError, match="Baz kur"):
        tedarik_planini_hesapla(veri, df, "a", "s", baz_kurlar={"USD": 0})
