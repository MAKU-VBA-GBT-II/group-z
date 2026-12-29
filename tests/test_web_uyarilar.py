"""Web GUI uyarıları için sentetik fixture testleri."""
from __future__ import annotations

import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
if str(KOK) not in sys.path:
    sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "src"))

import arayuz  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _fixture(ad: str) -> dict:
    return json.loads((FIXTURES / ad).read_text(encoding="utf-8"))


def _sonuc_oku(tmp_path: Path, fixture_ad: str) -> dict:
    run = tmp_path / "runs" / "oturum-test"
    run.mkdir(parents=True)
    (run / "ajan3.json").write_text(
        (FIXTURES / fixture_ad).read_text(encoding="utf-8"), encoding="utf-8"
    )
    return arayuz.sonuc_oku(tmp_path)


def test_uyarili_fixture_yalniz_icerik_alanlarini_aktarir(tmp_path):
    fixture = _fixture("ajan3_uyarili_test.json")
    sonuc = _sonuc_oku(tmp_path, "ajan3_uyarili_test.json")
    a3 = sonuc["ajan3"]

    assert a3["durum"] == "onay"
    assert a3["risk_durumu"] == "yuksek"
    assert a3["uyarilar"] == fixture["icerik"]["uyarilar"]
    assert a3["uyarilar"][0]["siparis_no"] == "TEST-SIP-001"
    assert a3["uyarilar"][0]["etki_tl"] == 1250.5


def test_uyarisiz_fixture_bos_liste_dondurur(tmp_path):
    sonuc = _sonuc_oku(tmp_path, "ajan3_uyarisiz_test.json")

    assert sonuc["ajan3"]["risk_durumu"] == "dusuk"
    assert sonuc["ajan3"]["uyarilar"] == []


def test_eksik_alan_fixture_risk_uretim_yapmaz(tmp_path):
    sonuc = _sonuc_oku(tmp_path, "ajan3_eksik_alan_test.json")

    assert sonuc["ajan3"]["risk_durumu"] is None
    assert sonuc["ajan3"]["uyarilar"] == []


def test_uyarilar_bolumu_ayri_risk_renkleri_ve_textcontent():
    html = arayuz.render_index()

    assert 'const pUyarilar = bolum("Uyarılar");' in html
    assert 'dusuk: "green"' in html
    assert 'orta: "yellow"' in html
    assert 'yuksek: "red"' in html
    assert 'dusuk: "Düşük"' in html
    assert 'orta: "Orta"' in html
    assert 'yuksek: "Yüksek"' in html
    assert 'yok.textContent = "uyarı yok";' in html
    for alan in ("siparis_no", "neden", "etki_tl", "oneri"):
        assert f"u.{alan}" in html
    assert "innerHTML" not in html
