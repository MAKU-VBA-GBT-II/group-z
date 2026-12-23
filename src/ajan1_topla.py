#!/usr/bin/env python3
"""Ajan 1 (Web Verisi Toplama): TCMB, Trading Economics (Playwright) ve Denizcilik GM.

Özellikler:
- Çıktı docs/mesaj-bicimi.md zarfına birebir uyar:
  mesaj_id, gonderen, alici, asama ("alma"), zaman (ISO 8601), kaynak, icerik,
  durum ("kabul" ya da "red").
- Varsayılan çıktı yolu: runs/<oturum-id>/ajan1.json (göreceli yol).
- Her kaynak için robots.txt kontrolü, istekler arası bekleme, zaman aşımı ve
  yeniden deneme vardır. Hatalar anlamlı mesajla bildirilir, program çökmez.
- Ajan 2 / Ajan 3'ten red zarfı gelirse (--red) gerekçe okunur, sorunlu
  alanların ait olduğu kaynaklar yeniden toplanır.

Kullanım (repo kök dizininden):
    python src/ajan1_topla.py
    python src/ajan1_topla.py --oturum-id oturum-01
    python src/ajan1_topla.py --cikti runs/oturum-01/ajan1.json
    python src/ajan1_topla.py --red runs/oturum-01/ajan2.json --oturum-id oturum-01
    python src/ajan1_topla.py --kismi      # bir kaynak başarısızsa eldekini yaz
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
from typing import Any, Callable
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

ZARF_ALANLARI = ("mesaj_id", "gonderen", "alici", "asama", "zaman",
                 "kaynak", "icerik", "durum")

DENEME_SAYISI = 2
DENEME_BEKLEME_SN = 3
# Çekirdek (config.json) zaman_asimi_sn = 180 ile keser; payı kalsın diye toplam süre sınırı.
# Yavaş/erişilemeyen sitelerde yeniden deneme, süre sınırı dolmadan önce bırakılır.
SURE_SINIRI_SN = 150
ILK_DENEME_MIN_KALAN_SN = 10   # bu kadar süre kalmadıysa yeni kaynağa başlama
YENIDEN_DENEME_MIN_KALAN_SN = 90  # bir deneme en kötü ~80 sn sürebilir


# --------------------------------------------------------------------------- #
# Yardımcılar
# --------------------------------------------------------------------------- #
def simdi_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def bugun_iso() -> str:
    return datetime.now().astimezone().date().isoformat()


def temizle(metin: object) -> str:
    """Loga/ekrana giden metinden yerel yol, token ve Bearer bilgisini siler."""
    s = str(metin)
    s = re.sub(r"[A-Za-z]:\\Users\\[^\s\\\"']+(\\[^\s\"']*)?", "<yerel-yol>", s)
    s = re.sub(r"/(Users|home)/[^\s/\"']+(/[^\s\"']*)?", "<yerel-yol>", s)
    s = re.sub(r"Bearer\s+[A-Za-z0-9._\-]+", "Bearer <gizli>", s, flags=re.I)
    s = re.sub(r"(token|api[_-]?key|userId|organizationId)\s*[=:]\s*\S+",
               r"\1=<gizli>", s, flags=re.I)
    return s


class KaynakHatasi(Exception):
    """Tek bir kaynağın alınamadığını, anlamlı mesajla bildirir."""

    def __init__(self, kaynak: str, neden: str):
        super().__init__(f"{kaynak}: {neden}")
        self.kaynak = kaynak
        self.neden = neden


def hata_nedeni(exc: Exception) -> tuple[str, bool]:
    """Hatayı okunur bir nedene çevirir; ikinci değer yeniden denemeye değer mi."""
    ad = type(exc).__name__
    if isinstance(exc, requests.Timeout):
        return "istek zaman aşımına uğradı", True
    if isinstance(exc, requests.ConnectionError):
        return "bağlantı kurulamadı (ağ ya da DNS sorunu)", True
    if isinstance(exc, requests.HTTPError):
        kod = exc.response.status_code if exc.response is not None else "?"
        return f"sunucu HTTP {kod} döndürdü", kod in (429, 500, 502, 503, 504)
    if isinstance(exc, ET.ParseError):
        return "yanıt beklenen XML biçiminde değil", False
    if isinstance(exc, PermissionError):
        return str(exc), False
    if ad == "TimeoutError":  # Playwright zaman aşımı
        return "sayfa ya da tablo zamanında yüklenmedi (gecikme/zaman aşımı)", True
    return str(exc) or ad, False


def kaynak_calistir(ad: str, fonksiyon: Callable[[], list[dict[str, Any]]],
                    bekleme_sn: float = DENEME_BEKLEME_SN,
                    son_an: float | None = None) -> list[dict[str, Any]]:
    """Kaynağı çalıştırır; geçici hatada yeniden dener, boş sonucu hata sayar.

    son_an (time.monotonic() cinsinden): toplam süre sınırı. Süre azsa yeni kaynağa
    başlanmaz ve yeniden denenmez; böylece Çekirdek'in zaman aşımına takılmadan,
    anlamlı bir hata ile dönülür.
    """
    son_neden = "bilinmeyen hata"
    for deneme in range(1, DENEME_SAYISI + 1):
        if son_an is not None:
            kalan = son_an - time.monotonic()
            gereken = ILK_DENEME_MIN_KALAN_SN if deneme == 1 else YENIDEN_DENEME_MIN_KALAN_SN
            if kalan < gereken:
                if deneme == 1:
                    raise KaynakHatasi(ad, "toplam süre sınırına ulaşıldı, kaynak denenmedi")
                son_neden += " (süre sınırı nedeniyle yeniden denenmedi)"
                break
        try:
            sonuc = fonksiyon()
            if not sonuc:
                raise KaynakHatasi(ad, "kaynak boş sonuç döndürdü")
            return sonuc
        except KaynakHatasi:
            raise
        except Exception as exc:  # noqa: BLE001 - hepsi anlamlı mesaja çevrilir
            son_neden, tekrar = hata_nedeni(exc)
            if not tekrar or deneme == DENEME_SAYISI:
                break
            time.sleep(bekleme_sn)
    raise KaynakHatasi(ad, temizle(son_neden))


def robots_izinli_mi(url: str, user_agent: str = "*") -> bool:
    """Hedef URL için robots.txt iznini denetler (fail-closed).

    robots.txt okunamazsa (ağ hatası) ya da HTTP 200 dışı yanıt gelirse güvenli
    tarafa geçilir ve False döner; yalnızca robots.txt başarıyla okunup izin
    veriyorsa True döner.
    """
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = urllib.robotparser.RobotFileParser()
    try:
        resp = requests.get(robots_url, headers={"User-Agent": USER_AGENT}, timeout=10)
        if resp.status_code != 200:
            return False  # 404/403/5xx: izin doğrulanamadı -> fail-closed
        rp.parse(resp.text.splitlines())
        return rp.can_fetch(user_agent, url)
    except Exception:
        return False  # ağ hatası/zaman aşımı: izin doğrulanamadı -> fail-closed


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


# --------------------------------------------------------------------------- #
# Kaynaklar
# --------------------------------------------------------------------------- #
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


# (emtia adı, birincil anahtarlar, varsayılan birim, vekil anahtarlar)
# Vekil: birincil satır tabloda yoksa kullanılır ve kayıtta açıkça işaretlenir.
HEDEF_EMTIALAR = [
    ("Alüminyum", ["aluminum", "aluminium"], "USD/T", []),
    ("Bakır", ["copper"], "USD/Lbs", []),
    ("Çelik", ["steel"], "CNY/T", []),
    ("Plastik / Polietilen", ["polyethylene", "polypropylene", "pvc", "naphtha"],
     "USD/T", ["crude oil"]),
    ("Ham Petrol / Nafta", ["crude oil", "brent", "wti"], "USD/Bbl", []),
]


def en_iyi_satir(ham_satirlar: list[dict[str, Any]], anahtarlar: list[str]) -> dict[str, Any] | None:
    """Önce tam ad, sonra ad başı, en son içerme eşleşmesini arar.

    Böylece "Aluminum" satırı varken "Scrap Aluminum" gibi yan ürüne düşülmez.
    """
    kosullar = (
        lambda ad, k: ad == k,
        lambda ad, k: ad.startswith(k),
        lambda ad, k: k in ad,
    )
    for kosul in kosullar:
        for satir in ham_satirlar:
            ad = satir["ad"].lower().strip()
            if any(kosul(ad, k) for k in anahtarlar):
                return satir
    return None


def emtia_esle(ham_satirlar: list[dict[str, Any]], cekme_zamani: str, tarih: str) -> list[dict[str, Any]]:
    """Ham tablo satırlarını hedef emtialara eşler; aynı satırı iki emtiaya sessizce yazmaz."""
    emtialar: list[dict[str, Any]] = []
    for emtia_adi, anahtarlar, varsayilan_birim, vekil_anahtarlar in HEDEF_EMTIALAR:
        bulunan = en_iyi_satir(ham_satirlar, anahtarlar)
        vekil = False
        if bulunan is None and vekil_anahtarlar:
            bulunan = en_iyi_satir(ham_satirlar, vekil_anahtarlar)
            vekil = bulunan is not None
        if bulunan is None:
            continue
        kayit = {
            "emtia_adi": emtia_adi,
            "kaynak_emtia_kodu": bulunan["ad"],
            "birim_fiyat_usd": round(float(bulunan["fiyat"]), 4),
            "birim": bulunan["birim"] or varsayilan_birim,
            "gunluk_degisim_yuzde": round(float(bulunan["degisim_pct"]), 2),
            "tarih": tarih,
            "kaynak": TE_COMMODITIES_URL,
            "uretim_zamani": cekme_zamani,
        }
        if vekil:
            kayit["vekil_kaynak"] = True
            kayit["not"] = f"{emtia_adi} satırı tabloda yok; '{bulunan['ad']}' vekil olarak kullanıldı"
        emtialar.append(kayit)
    return emtialar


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

    if not ham_satirlar:
        raise RuntimeError("Trading Economics tablosu yüklendi ama okunabilir satır yok.")

    cekme_zamani = simdi_iso()
    tarih = bugun_iso()

    emtialar = emtia_esle(ham_satirlar, cekme_zamani, tarih)

    if not emtialar:
        raise RuntimeError("Trading Economics emtia tablosundan beklenen emtialar çıkarılamadı.")
    return emtialar


def denizcilik_duyurulari_cek() -> list[dict[str, Any]]:
    """T.C. Denizcilik Genel Müdürlüğü duyurularını tarayıp liman riskini çıkarır."""
    if not robots_izinli_mi(DENIZCILIK_URL):
        raise PermissionError(f"robots.txt engeli: {DENIZCILIK_URL}")

    time.sleep(3)
    duyuru_metinleri: list[str] = []
    resp = requests.get(DENIZCILIK_URL, headers={"User-Agent": USER_AGENT}, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    for el in soup.select("a, h3, h4, .announcement-title, .news-title, li"):
        txt = " ".join(el.get_text(" ", strip=True).split())
        if len(txt) >= 12:
            duyuru_metinleri.append(txt)

    # Boş sayfayı "her liman normal" diye yorumlamak yanlış veri üretir.
    if not duyuru_metinleri:
        raise RuntimeError("Denizcilik GM sayfasında okunabilir duyuru metni bulunamadı.")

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


# icerik anahtarı -> (görünen ad, adres, fonksiyon adı)
KAYNAKLAR: dict[str, tuple[str, str, str]] = {
    "kurlar": ("TCMB", TCMB_URL, "tcmb_kurlari_cek"),
    "emtialar": ("Trading Economics", TE_COMMODITIES_URL, "trading_economics_emtia_cek"),
    "liman_duyurulari": ("T.C. Denizcilik GM", DENIZCILIK_URL, "denizcilik_duyurulari_cek"),
}


# --------------------------------------------------------------------------- #
# Mesaj üretimi ve doğrulama
# --------------------------------------------------------------------------- #
def topla(anahtarlar: list[str], bekleme_sn: float = DENEME_BEKLEME_SN,
          sure_siniri_sn: float | None = SURE_SINIRI_SN
          ) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    """Verilen icerik anahtarlarının kaynaklarını toplar; (veri, hata listesi) döner."""
    veri: dict[str, list[dict[str, Any]]] = {}
    hatalar: list[str] = []
    son_an = time.monotonic() + sure_siniri_sn if sure_siniri_sn else None
    for anahtar in anahtarlar:
        ad, _url, fonksiyon_adi = KAYNAKLAR[anahtar]
        fonksiyon = globals()[fonksiyon_adi]  # testlerde değiştirilebilsin diye
        try:
            veri[anahtar] = kaynak_calistir(ad, fonksiyon, bekleme_sn, son_an)
        except KaynakHatasi as hata:
            hatalar.append(f"{hata.kaynak}: {hata.neden}")
    return veri, hatalar


def mesaj_olustur(icerik_veri: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    kullanilan = [KAYNAKLAR[k] for k in KAYNAKLAR if k in icerik_veri]
    icerik: dict[str, Any] = {
        "kaynaklar": [url for _ad, url, _f in kullanilan],
        **{k: icerik_veri[k] for k in KAYNAKLAR if k in icerik_veri},
    }
    return {
        "mesaj_id": f"msg-a1-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "gonderen": "ajan1",
        "alici": "ajan2",
        "asama": "alma",
        "zaman": simdi_iso(),
        "kaynak": " + ".join(ad for ad, _u, _f in kullanilan),
        "icerik": icerik,
        "durum": "kabul",
    }


def mesaj_dogrula(mesaj: dict[str, Any]) -> list[str]:
    """Zarfı docs/mesaj-bicimi.md'ye göre denetler; hata listesi döndürür."""
    hatalar = [f"eksik alan: {a}" for a in ZARF_ALANLARI if a not in mesaj]
    fazla = [a for a in mesaj if a not in ZARF_ALANLARI]
    hatalar += [f"zarfta tanımsız alan: {a}" for a in fazla]
    if hatalar:
        return hatalar
    if mesaj["gonderen"] != "ajan1":
        hatalar.append("gonderen ajan1 olmalı")
    if mesaj["asama"] != "alma":
        hatalar.append("asama alma olmalı")
    if mesaj["durum"] not in ("kabul", "red"):
        hatalar.append("durum kabul ya da red olmalı")
    try:
        datetime.fromisoformat(mesaj["zaman"])
    except (TypeError, ValueError):
        hatalar.append("zaman ISO 8601 olmalı")
    if not isinstance(mesaj["icerik"], dict):
        hatalar.append("icerik nesne olmalı")
    return hatalar


# --------------------------------------------------------------------------- #
# Red zarfı
# --------------------------------------------------------------------------- #
def red_oku(yol: Path) -> dict[str, Any]:
    """Red zarfını okur ve doğrular (durum: red, hedef_ajan: ajan1, gerekce,
    sorunlu_alanlar). Zarf doğrudan dosyada ya da iç içe bir nesnede olabilir."""
    veri = json.loads(Path(yol).read_text(encoding="utf-8"))

    def bul(o: Any) -> dict[str, Any] | None:
        if isinstance(o, dict):
            if o.get("durum") == "red":
                return o
            for v in o.values():
                sonuc = bul(v)
                if sonuc:
                    return sonuc
        return None

    zarf = bul(veri)
    if zarf is None:
        raise ValueError("dosyada durum: red olan bir zarf bulunamadı")
    if zarf.get("hedef_ajan") != "ajan1":
        raise ValueError(f"red zarfı ajan1'e yönelik değil (hedef_ajan: {zarf.get('hedef_ajan')})")
    if not str(zarf.get("gerekce", "")).strip():
        raise ValueError("gerekçesiz red geçersizdir")
    alanlar = zarf.get("sorunlu_alanlar")
    if isinstance(alanlar, str):
        alanlar = [alanlar]
    if not isinstance(alanlar, list):
        raise ValueError("sorunlu_alanlar liste olmalı")
    zarf["sorunlu_alanlar"] = alanlar
    return zarf


def _sade(metin: object) -> str:
    return str(metin).lower().translate(str.maketrans("ıüöşçğİ", "iuoscgi"))


KAYNAK_IPUCLARI = {
    "kurlar": ["kur", "para_birimi", "alis", "satis", "tcmb", "usd", "eur"],
    "emtialar": ["emtia", "birim_fiyat", "gunluk_degisim", "trading",
                 "aluminyum", "bakir", "celik", "petrol", "nafta"],
    "liman_duyurulari": ["liman", "risk", "denizcilik", "duyuru"],
}


def etkilenen_kaynaklar(sorunlu_alanlar: list[Any]) -> list[str]:
    """Sorunlu alan adlarından hangi kaynakların yeniden toplanacağını bulur.
    Eşleşme yoksa hepsi yeniden toplanır."""
    bulunan = []
    for anahtar, ipuclari in KAYNAK_IPUCLARI.items():
        if any(ip in _sade(alan) for alan in sorunlu_alanlar for ip in ipuclari):
            bulunan.append(anahtar)
    return bulunan or list(KAYNAKLAR)


# --------------------------------------------------------------------------- #
# Çalıştırma
# --------------------------------------------------------------------------- #
def yaz(mesaj: dict[str, Any], cikti_yolu: Path) -> None:
    cikti_yolu.parent.mkdir(parents=True, exist_ok=True)
    cikti_yolu.write_text(json.dumps(mesaj, ensure_ascii=False, indent=2), encoding="utf-8")


def topla_ve_kaydet(cikti_yolu: Path, kismi: bool = False,
                    anahtarlar: list[str] | None = None,
                    onceki: dict[str, Any] | None = None,
                    bekleme_sn: float = DENEME_BEKLEME_SN,
                    sure_siniri_sn: float | None = SURE_SINIRI_SN) -> dict[str, Any]:
    """Kaynakları toplar, zarfı üretir/doğrular ve dosyaya yazar.

    kismi=False: herhangi bir kaynak başarısızsa RuntimeError (dosya yazılmaz).
    kismi=True : alınabilen kaynaklarla yazar, eksikleri icerik.eksik_kaynaklar'a koyar.
    onceki: yeniden toplamada, değişmeyen kaynakların önceki verisi.
    """
    hedef = anahtarlar or list(KAYNAKLAR)
    veri, hatalar = topla(hedef, bekleme_sn, sure_siniri_sn)
    if onceki:
        for k in KAYNAKLAR:
            if k not in hedef and k in onceki:
                veri[k] = onceki[k]
    if hatalar and (not kismi or not veri):
        raise RuntimeError("; ".join(hatalar))

    mesaj = mesaj_olustur(veri)
    if hatalar:
        mesaj["icerik"]["eksik_kaynaklar"] = hatalar
    sorunlar = mesaj_dogrula(mesaj)
    if sorunlar:
        raise RuntimeError("mesaj şemaya uymuyor: " + "; ".join(sorunlar))
    yaz(mesaj, cikti_yolu)
    return mesaj


def goreli(yol: Path, kok: Path) -> str:
    try:
        return yol.resolve().relative_to(kok).as_posix()
    except ValueError:
        return yol.name


def main(argv: list[str] | None = None) -> int:
    kok = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description="Ajan 1: Açık Web Piyasa Verisi Toplayıcı")
    ap.add_argument("--oturum-id", default=datetime.now().strftime("oturum-%Y%m%d-%H%M%S"),
                    help="runs/<oturum-id>/ajan1.json yolunu belirler")
    ap.add_argument("--cikti", help="Çıktı JSON yolu (verilmezse runs/<oturum-id>/ajan1.json)")
    ap.add_argument("--red", help="Ajan 2/3'ten gelen red zarfı (JSON) dosyası")
    ap.add_argument("--kismi", action="store_true",
                    help="Bir kaynak başarısız olsa da alınanları yaz")
    ap.add_argument("--sure-siniri", type=float, default=SURE_SINIRI_SN,
                    help=f"Toplam süre sınırı sn (varsayılan {SURE_SINIRI_SN}; Çekirdek 180 sn'de keser)")
    args = ap.parse_args(argv)

    cikti = Path(args.cikti) if args.cikti else Path("runs") / args.oturum_id / "ajan1.json"
    if not cikti.is_absolute():
        cikti = kok / cikti

    anahtarlar = None
    onceki = None
    try:
        if args.red:
            zarf = red_oku(Path(args.red))
            anahtarlar = etkilenen_kaynaklar(zarf["sorunlu_alanlar"])
            print(f"[AJAN 1 RED] gerekçe: {temizle(zarf['gerekce'])}")
            print(f"[AJAN 1 RED] yeniden toplanacak: {', '.join(anahtarlar)}")
            if cikti.exists():
                onceki = json.loads(cikti.read_text(encoding="utf-8")).get("icerik")
            if onceki is None:  # önceki veri yoksa hepsini yeniden topla
                anahtarlar = None

        mesaj = topla_ve_kaydet(cikti, kismi=args.kismi, anahtarlar=anahtarlar, onceki=onceki,
                              sure_siniri_sn=args.sure_siniri)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"[AJAN 1 HATA] {temizle(exc)}", file=sys.stderr)
        return 1

    icerik = mesaj["icerik"]
    print(
        f"[AJAN 1 BAŞARILI] {len(icerik.get('kurlar', []))} kur, "
        f"{len(icerik.get('emtialar', []))} emtia, "
        f"{len(icerik.get('liman_duyurulari', []))} liman kaydı -> {goreli(cikti, kok)}"
    )
    if "eksik_kaynaklar" in icerik:
        print(f"[AJAN 1 UYARI] eksik kaynaklar: {'; '.join(icerik['eksik_kaynaklar'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
