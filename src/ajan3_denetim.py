#!/usr/bin/env python3
"""Ajan 3 (Risk Denetimi ve Nihai Yönetici Raporlama).

Duyuru 12 ve Issue #49 uyumlu sürüm.
"""

from __future__ import annotations
import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

def simdi_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")

def red_zarfi_olustur(
    referans_mesaj_id: str,
    alici: str,
    hedef_ajan: str,
    gerekce: str,
    sorunlu_alanlar: list[dict[str, Any]],
    kaynak: str,
) -> dict[str, Any]:
    """Issue #49: alici eklendi, uretim_zamani -> zaman yapıldı."""
    return {
        "mesaj_id": f"red-a3-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "referans_mesaj_id": referans_mesaj_id or "bilinmiyor",
        "gonderen": "ajan3",
        "alici": alici,
        "hedef_ajan": hedef_ajan,
        "durum": "red",
        "gerekce": gerekce,
        "sorunlu_alanlar": sorunlu_alanlar,
        "zaman": simdi_iso(),
        "kaynak": kaynak,
    }

def plan_girdisini_dogrula(veri: Any, kaynak_yol: str) -> tuple[bool, dict[str, Any] | None]:
    if not isinstance(veri, dict):
        return False, red_zarfi_olustur(
            "bilinmiyor", "ajan2", "ajan2",
            "Girdi geçerli bir JSON nesnesi değil.",
            [{"alan": "root", "beklenen": "JSON object", "gelen": type(veri).__name__}],
            kaynak_yol,
        )

    mesaj_id = str(veri.get("mesaj_id") or "").strip()
    gonderen = str(veri.get("gonderen") or "ajan2")
    sorunlar: list[dict[str, Any]] = []

    if not mesaj_id:
        sorunlar.append({"alan": "mesaj_id", "beklenen": "dolu mesaj kimliği", "gelen": veri.get("mesaj_id")})  

    if veri.get("durum") not in ("onay", "kabul"):
        sorunlar.append({"alan": "durum", "beklenen": "onay veya kabul", "gelen": veri.get("durum")})

    icerik = veri.get("icerik")
    if not isinstance(icerik, dict):
        sorunlar.append({"alan": "icerik", "beklenen": "JSON object", "gelen": icerik})
    
    if sorunlar:
        return False, red_zarfi_olustur(
            mesaj_id, gonderen, "ajan2",
            "Ajan 2 planında şema veya izlenebilirlik eksikliği tespit edildi.",
            sorunlar,
            kaynak_yol,
        )
    return True, None

def denetim_calistir(
    veri: dict[str, Any],
    kaynak_yol: str,
    kur_esik: float = 10.0,
    emtia_esik: float = 15.0,
) -> dict[str, Any]:
    plan = veri["icerik"]["tedarik_plani"]
    ozet = veri["icerik"]["ozet"]
    ihlal_listesi: list[dict[str, Any]] = []

    for satir in plan:
        sid = satir.get("siparis_id", "bilinmiyor")
        kur_pct = float(satir.get("kur_degisim_yuzde", 0.0))
        emtia_pct = float(satir.get("emtia_fiyat_sapma_yuzde", 0.0))
        liman_risk = float(satir.get("liman_risk_katsayisi", 1.0))
        liman_aksama = bool(satir.get("liman_aksama_riski", False))

        if abs(kur_pct) > kur_esik:
            ihlal_listesi.append({"siparis_id": sid, "alan": "kur_degisim_yuzde", "beklenen": f"<= %{kur_esik}", "gelen": kur_pct})
        if abs(emtia_pct) > emtia_esik:
            ihlal_listesi.append({"siparis_id": sid, "alan": "emtia_fiyat_sapma_yuzde", "beklenen": f"<= %{emtia_esik}", "gelen": emtia_pct})
        if liman_aksama or liman_risk >= 1.5:
            ihlal_listesi.append({"siparis_id": sid, "alan": "liman_aksama_riski", "beklenen": "risk < 1.5", "gelen": f"{liman_risk}"})

    if ihlal_listesi:
        return red_zarfi_olustur(
            veri["mesaj_id"], veri["gonderen"], "ajan2",
            "Risk denetim eşikleri aşıldı.",
            ihlal_listesi,
            kaynak_yol
        )

    # Onay Çıktısı - Issue #49: alici: kullanici, uretim_zamani -> zaman
    zaman = simdi_iso()
    return {
        "mesaj_id": f"msg-a3-onay-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "referans_mesaj_id": veri["mesaj_id"],
        "gonderen": "ajan3",
        "alici": "kullanici",
        "asama": "teslim",
        "durum": "onay",
        "zaman": zaman,
        "kaynak": kaynak_yol,
        "denetim_kurallari": {
            "kur_sicrama_esik_yuzde": kur_esik,
            "emtia_sapma_esik_yuzde": emtia_esik,
            "liman_maks_katsayi": 1.5,
        },
        "sonuc": {
            "toplam_denetlenen_siparis": len(plan),
            "ihlal_sayisi": 0,
            "risk_durumu": "Düşük / Kabul Edilebilir",
            "ozet": ozet,
            "kaynak": ozet["kaynak"],
            "zaman": zaman,
        },
    }

def markdown_raporu_olustur(onay_cikti: dict[str, Any]) -> str:
    sonuc = onay_cikti["sonuc"]
    ozet = sonuc["ozet"]
    return f"""# Yönetici Tedarik Risk Denetim Raporu (Ajan 3)

- **Rapor Kimliği:** `{onay_cikti['mesaj_id']}`
- **Denetim Durumu:** **ONAYLANDI**
- **Üretim Zamanı:** `{onay_cikti['zaman']}`

## 1. Maliyet Özeti
- Toplam Baz Maliyet: {ozet['toplam_baz_maliyet_tl']:,.2f} TL
- Döviz Maruziyet Oranı: %{ozet['doviz_maruziyet_orani'] * 100:.2f}
"""

def main():
    kok = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser()
    parser.add_argument("--girdi", default=str(kok / "data" / "ajan2_cikti.json"))
    parser.add_argument("--cikti", default=str(kok / "data" / "ajan3_onay_cikti.json"))
    parser.add_argument("--rapor", default=str(kok / "reports" / "ajan3_onay_raporu.md"))
    args = parser.parse_args()

    if not Path(args.girdi).exists():
        print(f"Girdi bulunamadı: {args.girdi}")
        return

    veri = json.loads(Path(args.girdi).read_text(encoding="utf-8"))
    gecerli, red = plan_girdisini_dogrula(veri, "data/ajan2_cikti.json")
    
    if not gecerli:
        sonuc = red
    else:
        sonuc = denetim_calistir(veri, "data/ajan2_cikti.json")

    Path(args.cikti).write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")
    if sonuc["durum"] == "onay":
        Path(args.rapor).parent.mkdir(parents=True, exist_ok=True)
        Path(args.rapor).write_text(markdown_raporu_olustur(sonuc), encoding="utf-8")
        print(f"Onay verildi: {args.cikti}")
    else:
        print(f"Reddedildi: {args.cikti}")

if __name__ == "__main__":
    main()
