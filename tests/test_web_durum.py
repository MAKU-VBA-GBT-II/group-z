"""Yeni koşuda eski durumun sıfırlanması ve açılışta 'Bekliyor' durumu.

Regression testi: GUI yeniden açıldığında veya yeni koşu başladığında
eski koşudan kalan durum/karar dosyaları ve bellek durumu gösterilmemeli.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "src"))

import arayuz  # noqa: E402


def _uygulama(tmp_path: Path) -> arayuz.WebGuiApplication:
    return arayuz.WebGuiApplication(
        tmp_path,
        sys.executable,
        command_factory=lambda csv_path, price, commodity: [
            sys.executable, "-c", "import time; time.sleep(60)"
        ],
    )


def test_acilis_olmadan_bekliyor(tmp_path):
    app = _uygulama(tmp_path)
    try:
        snap = app.snapshot()
        assert snap["status"] == {"ajan1": "Bekliyor", "ajan2": "Bekliyor", "ajan3": "Bekliyor"}
        html = arayuz.render_index()
        assert 'id="status-ajan1">Bekliyor' in html
        assert 'id="status-ajan2">Bekliyor' in html
        assert 'id="status-ajan3">Bekliyor' in html
    finally:
        app.close()


def test_yeni_kosuda_eski_ipc_dosyalari_sifirlanir(tmp_path):
    app = _uygulama(tmp_path)
    try:
        # Eski koşudan kalan IPC dosyaları ve bellek durumu taklit et
        eski = app.temp_path / "run-eski"
        eski.mkdir()
        (eski / "event-000001-abcd1234.json").write_text(
            json.dumps({"type": "status", "agent": "ajan1", "status": "Reddedildi"}),
            encoding="utf-8",
        )
        (eski / "decision-0123456789abcdef.json").write_text(
            json.dumps({"decision": "reddet"}), encoding="utf-8"
        )
        (eski / "shutdown.json").write_text(json.dumps({"shutdown": True}), encoding="utf-8")
        app.ipc_path = eski
        app.status_by_agent = {"ajan1": "Reddedildi"}
        app.events = [{"type": "status", "agent": "ajan1", "status": "Reddedildi"}]

        app.start(None)  # /start çağrısı

        # Yeni IPC dizini ve eski dosyaların silinmesi
        assert app.ipc_path != eski
        assert not (eski / "event-000001-abcd1234.json").exists()
        assert not (eski / "decision-0123456789abcdef.json").exists()
        assert not (eski / "shutdown.json").exists()
        # Bellek durumu da sıfırlanmış
        assert app.status_by_agent == {}
        assert app.events == []
        # Yeni koşuda ilk gösterim eski durum değil, "Bekliyor"
        snap = app.snapshot()
        assert snap["status"]["ajan1"] == "Bekliyor"
    finally:
        app.close()
