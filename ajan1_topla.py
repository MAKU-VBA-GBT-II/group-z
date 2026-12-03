#!/usr/bin/env python3
"""Ajan 1 (Web Verisi Toplama): TCMB, Trading Economics (Playwright) ve Denizcilik GM.

Özellikler:
- Her kaynak için robots.txt kontrolü yapar ve istekler arası bekleme kuralına uyar.
- Trading Economics dinamik JS tablosunu Playwright (Edge/Chromium headless) ile çeker.
- Çıktıyı docs/mesaj-bicimi.md şemasına birebir uygun JSON olarak kaydeder.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.robotparser
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

TCMB_URL = "https://www.tcmb.gov.tr/kurlar/today.xml"
TE_COMMODITIES_URL = "https://tradingeconomics.com/commodities"
DENIZCILIK_URL = "https://denizcilik.uab.gov.tr/duyurular"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

LIMANLAR = [
    ("Ambarlı Limanı (İstanbul)", ["ambarlı", "ambarli", "istanbul"]),
    ("Alsancak Limanı (İzmir)", ["alsancak", "izmir"]),
    ("Mersin Uluslararası Limanı", ["mersin"]),
    ("Samsunport Limanı", ["samsun", "samsunport"]),
    ("Derince Aktarma / Kocaeli", ["derince", "kocaeli", "izmit"]),
]

AKSAMA_ANAHTAR_KELIMELER = [
    "fırtına", "firtina", "kapalı", "kapali", "kısıt", "kisit",
    "grev", "aksama", "durdurul", "olumsuz hava", "uyarı", "uyari",
]


def simdi_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def bugun_iso() -> str:
    return datetime.now().astimezone().date().isoformat()


def robots_izinli_mi(url: str, user_agent: str = "*") -> bool:
    """Hedef URL için robots.txt iznini denetler."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = urllib.robotparser.RobotFileParser()
    try:
        resp = requests.get(robots_url, headers={"User-Agent": USER_AGENT}, timeout=10)
        if resp.status_code == 200:
            rp.parse(resp.text.splitlines())
            return rp.can_fetch(user_agent, url)
        # 404/erişilemeyen robots.txt durumunda açık kamusal sayfa kabul edilir
        return True
    except Exception:
        return True


def sayi_ayristir(metin: str) -> float | None:
    temiz = re.sub(r"[^\d.,+\-]", "", metin.strip())
    if not temiz:
        return None
    if "," in temiz and "." in temiz:
        temiz = temiz.replace(",", "")
    elif "," in temiz:
        temiz = temiz.replace(",", ".")
    try:
        return float(temiz)
    except ValueError:
        return None


def tcmb_kurlari_cek() -> list[dict[str, Any]]:
    """TCMB today.xml üzerinden USD ve EUR gösterge kurlarını çeker."""
    if not robots_izinli_mi(TCMB_URL):
        raise PermissionError(f"robots.txt engeli: {TCMB_URL}")

    time.sleep(2)
    resp = requests.get(TCMB_URL, headers={"User-Agent": USER_AGENT}, timeout=15)
    resp.raise_for_status()
    kok = ET.fromstring(resp.content)
    tarih_ham = kok.attrib.get("Date", "")
    tarih = bugun_iso()
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", tarih_ham):
        ay, gun, yil = tarih_ham.split("/")
        tarih = f"{yil}-{ay}-{gun}"

    kurlar: list[dict[str, Any]] = []
    cekme_zamani = simdi_iso()
    for kur in kok.findall("Currency"):
        kod = kur.attrib.get("CurrencyCode")
        if kod not in ("USD", "EUR"):
            continue
        alis_txt = (kur.findtext("ForexBuying") or "").strip()
        satis_txt = (kur.findtext("ForexSelling") or "").strip()
        if not alis_txt or not satis_txt:
            continue
        kurlar.append(
            {
                "para_birimi": kod,
                "alis": round(float(alis_txt), 4),
                "satis": round(float(satis_txt), 4),
                "tarih": tarih,
                "kaynak": TCMB_URL,
                "uretim_zamani": cekme_zamani,
            }
        )
    if len(kurlar) < 2:
        raise RuntimeError("TCMB XML yanıtından USD/EUR kurları ayrıştırılamadı.")
    return kurlar


def trading_economics_emtia_cek() -> list[dict[str, Any]]:
    """Playwright (Headless Edge/Chromium) ile Trading Economics emtia tablosunu çeker."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright kurulu değil. Kurulum için: pip install playwright && playwright install chromium"
        ) from exc

    if not robots_izinli_mi(TE_COMMODITIES_URL):
        raise PermissionError(f"robots.txt engeli: {TE_COMMODITIES_URL}")

    ham_satirlar: list[dict[str, Any]] = []
    with sync_playwright() as p:
        tarayici = None
        for kanal in ("msedge", None):
            try:
                if kanal:
                    tarayici = p.chromium.launch(channel=kanal, headless=True)
                else:
                    tarayici = p.chromium.launch(headless=True)
                break
            except Exception:
                continue
        if tarayici is None:
            raise RuntimeError("Playwright ile Edge veya Chromium başlatılamadı.")

        try:
            baglam = tarayici.new_context(user_agent=USER_AGENT, locale="en-US")
            sayfa = baglam.new_page()
            sayfa.goto(TE_COMMODITIES_URL, wait_until="domcontentloaded", timeout=45000)
            sayfa.wait_for_selector("table tbody tr", timeout=20000)
            time.sleep(5)  # Polite bekleme + JS tablo tamamlanması

            satirlar = sayfa.query_selector_all("table tbody tr")
            for tr in satirlar:
                hucreler = tr.query_selector_all("td")
                if len(hucreler) < 4:
                    continue
                ad_metin = hucreler[0].inner_text().strip().splitlines()[0].strip()
                fiyat = sayi_ayristir(hucreler[1].inner_text())
                degisim_pct = sayi_ayristir(hucreler[3].inner_text())
                birim_metin = ""
                if len(hucreler[0].inner_text().splitlines()) > 1:
                    birim_metin = hucreler[0].inner_text().splitlines()[1].strip()
                if ad_metin and fiyat is not None:
                    ham_satirlar.append(
                        {
                            "ad": ad_metin,
                            "fiyat": fiyat,
                            "degisim_pct": degisim_pct if degisim_pct is not None else 0.0,
                            "birim": birim_metin or "USD",
                        }
                    )
        finally:
            tarayici.close()

    cekme_zamani = simdi_iso()
    tarih = bugun_iso()

    hedef_eslesme = [
        ("Alüminyum", ["aluminum", "aluminium"], "USD/T"),
        ("Bakır", ["copper"], "USD/Lbs"),
        ("Çelik", ["steel"], "CNY/T"),
        ("Plastik / Polietilen", ["polyethylene", "naphtha", "brent", "crude oil"], "USD/Bbl"),
        ("Ham Petrol / Nafta", ["crude oil", "brent", "wti"], "USD/Bbl"),
    ]

    emtialar: list[dict[str, Any]] = []
    for emtia_adi, anahtarlar, varsayilan_birim in hedef_eslesme:
        bulunan = None
        for s in ham_satirlar:
            ad_kucuk = s["ad"].lower()
            if any(k in ad_kucuk for k in anahtarlar):
                bulunan = s
                break
        if bulunan:
            emtialar.append(
                {
                    "emtia_adi": emtia_adi,
                    "kaynak_emtia_kodu": bulunan["ad"],
                    "birim_fiyat_usd": round(float(bulunan["fiyat"]), 4),
                    "birim": bulunan["birim"] or varsayilan_birim,
                    "gunluk_degisim_yuzde": round(float(bulunan["degisim_pct"]), 2),
                    "tarih": tarih,
                    "kaynak": TE_COMMODITIES_URL,
                    "uretim_zamani": cekme_zamani,
                }
            )

    if not emtialar:
        raise RuntimeError("Trading Economics emtia tablosundan beklenen emtialar çıkarılamadı.")
    return emtialar


def denizcilik_duyurulari_cek() -> list[dict[str, Any]]:
    """T.C. Denizcilik Genel Müdürlüğü duyurularını tarayıp liman riskini çıkarır."""
    if not robots_izinli_mi(DENIZCILIK_URL):
        raise PermissionError(f"robots.txt engeli: {DENIZCILIK_URL}")

    time.sleep(3)
    duyuru_metinleri: list[str] = []
    try:
        resp = requests.get(DENIZCILIK_URL, headers={"User-Agent": USER_AGENT}, timeout=20)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for el in soup.select("a, h3, h4, .announcement-title, .news-title, li"):
            txt = " ".join(el.get_text(" ", strip=True).split())
            if len(txt) >= 12:
                duyuru_metinleri.append(txt)
    except Exception as exc:
        raise RuntimeError(f"Denizcilik GM sayfası okunamadı: {exc}") from exc

    cekme_zamani = simdi_iso()
    tarih = bugun_iso()
    liman_duyurulari: list[dict[str, Any]] = []

    for liman_adi, liman_anahtarlar in LIMANLAR:
        eslesen = [
            m for m in duyuru_metinleri
            if any(lk in m.lower() for lk in liman_anahtarlar)
            and any(ak in m.lower() for ak in AKSAMA_ANAHTAR_KELIMELER)
        ]
        if eslesen:
            durum = "Aksama"
            risk = 1.65
            baslik = eslesen[0][:140]
        else:
            durum = "Normal"
            risk = 1.0
            baslik = "Aktif liman aksama duyurusu tespit edilmedi"

        liman_duyurulari.append(
            {
                "liman_adi": liman_adi,
                "durum": durum,
                "risk_katsayisi": risk,
                "baslik": baslik,
                "tarih": tarih,
                "kaynak": DENIZCILIK_URL,
                "uretim_zamani": cekme_zamani,
            }
        )

    return liman_duyurulari


def topla_ve_kaydet(cikti_yolu: Path) -> dict[str, Any]:
    kurlar = tcmb_kurlari_cek()
    emtialar = trading_economics_emtia_cek()
    limanlar = denizcilik_duyurulari_cek()

    zaman = simdi_iso()
    mesaj = {
        "mesaj_id": f"msg-a1-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "gonderen": "ajan1",
        "alici": "ajan2",
        "asama": "teslim",
        "durum": "onay",
        "uretim_zamani": zaman,
        "kaynak": "TCMB + Trading Economics + T.C. Denizcilik GM",
        "kaynaklar": [TCMB_URL, TE_COMMODITIES_URL, DENIZCILIK_URL],
        "icerik": {
            "kurlar": kurlar,
            "emtialar": emtialar,
            "liman_duyurulari": limanlar,
        },
    }

    cikti_yolu.parent.mkdir(parents=True, exist_ok=True)
    cikti_yolu.write_text(json.dumps(mesaj, ensure_ascii=False, indent=2), encoding="utf-8")
    return mesaj


def main() -> int:
    kok = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Ajan 1: Açık Web Piyasa Verisi Toplayıcı")
    parser.add_argument(
        "--cikti",
        default=str(kok / "data" / "ajan1_gercek_cikti.json"),
        help="Çıktı JSON dosya yolu",
    )
    args = parser.parse_args()

    try:
        mesaj = topla_ve_kaydet(Path(args.cikti))
        icerik = mesaj["icerik"]
        print(
            f"[AJAN 1 BAŞARILI] {len(icerik['kurlar'])} kur, "
            f"{len(icerik['emtialar'])} emtia, "
            f"{len(icerik['liman_duyurulari'])} liman kaydı -> {args.cikti}"
        )
        return 0
    except Exception as exc:
        print(f"[AJAN 1 HATA] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
