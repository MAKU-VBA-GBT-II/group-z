#!/usr/bin/env python3
"""Ajan 3 (Risk Denetimi ve Nihai Yönetici Raporlama).

Duyuru 12 ve Issue #49 uyumlu sürüm.
"""

from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

def simdi_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")

def goreceli_yol(yol: str | Path) -> str:
    try:
        kok = Path(__file__).resolve().parent.parent
        p = Path(yol).resolve()
        return str(p.relative_to(kok.resolve()))
    except Exception:
        return str(yol)

def red_zarfi_olustur(
    mesaj_id: str,
    alici: str,
    hedef_ajan: str,
    gerekce: str,
    sorunlu_alanlar: list[dict[str, Any]],
) -> dict[str, Any]:
    """Issue #49: Red zarfı sözleşmedeki alanlarla birebir eşleşir.
    Alanlar: durum, hedef_ajan, gerekce, sorunlu_alanlar, mesaj_id, gonderen, alici, zaman.
    """
    return {
        "durum": "red",
        "hedef_ajan": hedef_ajan,
        "gerekce": gerekce,
        "sorunlu_alanlar": sorunlu_alanlar,
        "mesaj_id": mesaj_id or "bilinmiyor",
        "gonderen": "ajan3",
        "alici": alici,
        "zaman": simdi_iso(),
    }

def plan_girdisini_dogrula(veri: Any, kaynak_yol: str) -> tuple[bool, dict[str, Any] | None]:
    if not isinstance(veri, dict):
        return False, red_zarfi_olustur(
            "bilinmiyor", "ajan2", "ajan2",
            "Girdi geçerli bir JSON nesnesi değil.",
            [{"alan": "root", "beklenen": "JSON object", "gelen": type(veri).__name__}],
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
    else:
        ozet = icerik.get("ozet")
        if not isinstance(ozet, dict) or not ozet.get("uretim_zamani"):
            sorunlar.append({"alan": "icerik.ozet", "beklenen": "dolu ozet ve uretim_zamani", "gelen": ozet})
        
        tedarik_plani = icerik.get("tedarik_plani")
        if not isinstance(tedarik_plani, list):
            sorunlar.append({"alan": "icerik.tedarik_plani", "beklenen": "liste", "gelen": tedarik_plani})
        else:
            for idx, satir in enumerate(tedarik_plani):
                if isinstance(satir, dict) and not satir.get("kaynak"):
                    sorunlar.append({"alan": f"icerik.tedarik_plani[{idx}].kaynak", "beklenen": "dolu kaynak", "gelen": satir.get("kaynak")})
    
    if sorunlar:
        return False, red_zarfi_olustur(
            mesaj_id or "bilinmiyor", gonderen, "ajan2",
            "Ajan 2 planında şema veya izlenebilirlik eksikliği tespit edildi.",
            sorunlar,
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
            veri.get("mesaj_id", "bilinmiyor"),
            veri.get("gonderen", "ajan2"),
            "ajan2",
            "Risk denetim eşikleri aşıldı.",
            ihlal_listesi,
        )

    zaman = simdi_iso()
    return {
        "mesaj_id": f"msg-a3-onay-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "referans_mesaj_id": veri.get("mesaj_id", "bilinmiyor"),
        "gonderen": "ajan3",
        "alici": "cekirdek",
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
            "emtia_ozeti": "Alüminyum ve diğer emtialar kabul edilebilir seviyede.",
            "kaynak": ozet.get("kaynak", kaynak_yol),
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
- Toplam Baz Maliyet: {ozet.get('toplam_baz_maliyet_tl', 0.0):,.2f} TL
- Döviz Maruziyet Oranı: %{ozet.get('doviz_maruziyet_orani', 0.0) * 100:.2f}

## 2. Denetim Bilgileri
| Kaynak | Zaman |
|---|---|
| {sonuc.get('kaynak', 'bilinmiyor')} | {onay_cikti['zaman']} |
"""

def calistir(girdi_yol: str | Path, cikti_yol: str | Path, rapor_yol: str | Path) -> dict[str, Any]:
    girdi_path = Path(girdi_yol)
    cikti_path = Path(cikti_yol)
    rapor_path = Path(rapor_yol)

    if not girdi_path.exists():
        raise FileNotFoundError(f"Girdi bulunamadı: {girdi_path}")

    veri = json.loads(girdi_path.read_text(encoding="utf-8"))
    kaynak_str = goreceli_yol(girdi_path)
    gecerli, red = plan_girdisini_dogrula(veri, kaynak_str)
    
    if not gecerli:
        sonuc = red
    else:
        sonuc = denetim_calistir(veri, kaynak_str)

    cikti_path.parent.mkdir(parents=True, exist_ok=True)
    cikti_path.write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")
    
    if sonuc.get("durum") == "onay":
        rapor_path.parent.mkdir(parents=True, exist_ok=True)
        rapor_path.write_text(markdown_raporu_olustur(sonuc), encoding="utf-8")
        
    return sonuc

def main():
    kok = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser()
    parser.add_argument("--girdi", default=str(kok / "data" / "ajan2_cikti.json"))
    parser.add_argument("--cikti", default=None)
    parser.add_argument("--rapor", default=None)
    args = parser.parse_args()

    girdi_path = Path(args.girdi)
    if args.cikti:
        cikti_path = Path(args.cikti)
    else:
        if "runs" in girdi_path.parts:
            cikti_path = girdi_path.parent / "ajan3.json"
        else:
            cikti_path = kok / "data" / "ajan3_onay_cikti.json"

    if args.rapor:
        rapor_path = Path(args.rapor)
    else:
        if "runs" in girdi_path.parts:
            rapor_path = girdi_path.parent / "ajan3_raporu.md"
        else:
            rapor_path = kok / "reports" / "ajan3_onay_raporu.md"

    try:
        sonuc = calistir(girdi_path, cikti_path, rapor_path)
        if sonuc.get("durum") == "onay":
            print(f"Onay verildi: {cikti_path}")
        else:
            print(f"Reddedildi: {cikti_path}")
    except Exception as e:
        print(f"Hata: {e}")

if __name__ == "__main__":
    main()
