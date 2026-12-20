import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "src"))

from ajan2_analiz import piyasa_girdisini_dogrula  # noqa: E402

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