"""Başlat/İptal formlarının sayfa navigasyonu olmadan fetch ile çalışması.

Regression testi: form native submit ile /start veya /cancel sayfasına
gitmemeli; Başlat FormData ile fetch POST etmeli, sayfa açık kalmalı.
"""
from __future__ import annotations

import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "src"))

import arayuz  # noqa: E402


def test_baslat_formu_sayfada_kalir_fetch_ile():
    html = arayuz.render_index()
    # Native form submit navigasyonu kalmamalı
    assert 'action="/start"' not in html
    assert 'action="/cancel"' not in html
    # JS preventDefault + FormData + fetch
    assert "preventDefault" in html
    assert "new FormData" in html
    assert 'fetch("/start"' in html
    assert 'fetch("/cancel"' in html
    # polling ve sonuç bölümü yerinde durmalı
    assert "olaylariYukle" in html
    assert 'id="sonuc"' in html
    # XSS yasağı: innerHTML kullanılmamalı
    assert "innerHTML" not in html
