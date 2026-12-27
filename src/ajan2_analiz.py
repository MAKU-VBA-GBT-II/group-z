#!/usr/bin/env python3
"""Ajan 2 (Veri Birleştirme ve Tedarik Optimizasyonu).

Üç aşamayı yürütür:
1. ajan2-alma: Ajan 1 piyasa verisini ve sentetik sipariş CSV'sini doğrular;
   eksik alan / geçersiz kaynak / bayat tarih durumunda red zarfı döndürür.
2. ajan2-isleme: pandas ile piyasa kurlarını, emtia değişimlerini ve liman risklerini
   siparişlerle birleştirip tedarikçi bazlı maliyet optimizasyonu yapar.
3. ajan2-teslim: Sonucu docs/mesaj-bicimi.md şemasına uygun JSON olarak yazar.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd

# Şirket bütçe dönemi referansı: TCMB döviz satış kuru, 01.12.2026
BAZ_KURLAR = {"TRY": 1.0, "USD": 50.8380, "EUR": 55.4804}
ZORUNLU_SIPARIS_SUTUNLARI = ("para_birimi", "ilgili_emtia", "teslimat_limani")


def simdi_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def iso_ayristir(deger: Any) -> datetime | None:
    if not isinstance(deger, str) or not deger.strip():
        return None
    try:
        dt = datetime.fromisoformat(deger.strip())
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone(timedelta(hours=3)))
        return dt
    except ValueError:
        return None


def red_zarfi_olustur(
    referans_mesaj_id: str,
    gerekce: str,
    sorunlu_alanlar: list[dict[str, Any]],
    kaynak: str,
) -> dict[str, Any]:
    return {
        "mesaj_id": referans_mesaj_id or "bilinmiyor",
        "alici": "ajan1",
        "gonderen": "ajan2",
        "durum": "red",
        "hedef_ajan": "ajan1",
        "gerekce": gerekce,
        "sorunlu_alanlar": sorunlu_alanlar,
        "zaman": simdi_iso(),
        "kaynak": kaynak,
    }


def piyasa_girdisini_dogrula(
    veri: Any,
    kaynak_yol: str,
    max_yas_saat: int = 72,
    referans_zaman: datetime | None = None,
) -> tuple[bool, dict[str, Any] | None]:
    """ajan2-alma: Şema, kaynak izlenebilirliği ve bayat tarih denetimi."""
    sorunlar: list[dict[str, Any]] = []
    if not isinstance(veri, dict):
        return False, red_zarfi_olustur(
            "bilinmiyor",
            "Girdi geçerli bir JSON nesnesi değil.",
            [{"alan": "root", "beklenen": "JSON object", "gelen": type(veri).__name__}],
            kaynak_yol,
        )

    mesaj_id = str(veri.get("mesaj_id") or "")
    zaman_degeri = veri.get("zaman") or veri.get("uretim_zamani")
    for alan in ("mesaj_id", "gonderen", "alici", "durum", "icerik"):
        if alan not in veri or veri[alan] in (None, ""):
            sorunlar.append({"alan": alan, "beklenen": "dolu zorunlu alan", "gelen": veri.get(alan)})

    if veri.get("durum") not in ("onay", "kabul"):
        sorunlar.append({"alan": "durum", "beklenen": "kabul veya onay", "gelen": veri.get("durum")})

    uretim_dt = iso_ayristir(zaman_degeri)
    simdi = referans_zaman or datetime.now().astimezone()
    if uretim_dt is None:
        sorunlar.append(
            {
                "alan": "zaman",
                "beklenen": "ISO 8601 tarih-saat",
                "gelen": zaman_degeri,
            }
        )
    else:
        yas_saat = (simdi - uretim_dt).total_seconds() / 3600.0
        if yas_saat > max_yas_saat:
            sorunlar.append(
                {
                    "alan": "zaman",
                    "beklenen": f"<= {max_yas_saat} saatlik güncel veri",
                    "gelen": f"{zaman_degeri} ({yas_saat:.1f} saat önce)",
                }
            )

    icerik = veri.get("icerik")
    if isinstance(icerik, dict):
        for liste_adi in ("kurlar", "emtialar", "liman_duyurulari"):
            liste = icerik.get(liste_adi)
            if not isinstance(liste, list) or len(liste) == 0:
                sorunlar.append(
                    {
                        "alan": f"icerik.{liste_adi}",
                        "beklenen": "en az 1 öğeli liste",
                        "gelen": liste,
                    }
                )
                continue
            for idx, oge in enumerate(liste):
                if not isinstance(oge, dict):
                    sorunlar.append(
                        {"alan": f"icerik.{liste_adi}[{idx}]", "beklenen": "object", "gelen": str(oge)}
                    )
                    continue
                if not str(oge.get("kaynak") or "").strip():
                    sorunlar.append(
                        {
                            "alan": f"icerik.{liste_adi}[{idx}].kaynak",
                            "beklenen": "geçerli kaynak URL",
                            "gelen": oge.get("kaynak"),
                        }
                    )
                if iso_ayristir(oge.get("uretim_zamani")) is None:
                    sorunlar.append(
                        {
                            "alan": f"icerik.{liste_adi}[{idx}].uretim_zamani",
                            "beklenen": "ISO 8601 tarih-saat",
                            "gelen": oge.get("uretim_zamani"),
                        }
                    )

        for idx, kur in enumerate(icerik.get("kurlar", []) or []):
            if isinstance(kur, dict):
                satis = kur.get("satis")
                if not isinstance(satis, (int, float)) or satis <= 0:
                    sorunlar.append(
                        {
                            "alan": f"icerik.kurlar[{idx}].satis",
                            "beklenen": "> 0",
                            "gelen": satis,
                        }
                    )

    if sorunlar:
        gerekce = "; ".join(f"{s['alan']} ({s['beklenen']} beklenirken {s['gelen']})" for s in sorunlar[:3])
        return False, red_zarfi_olustur(mesaj_id, gerekce, sorunlar, kaynak_yol)
    return True, None


def en_iyi_tedarikci_haritasi(df: pd.DataFrame) -> dict[str, str]:
    """Emtia bazında düşük gecikme ve düşük birim fiyat dengesiyle en uygun tedarikçiyi seçer."""
    gecikme = (df["teslimat_durumu"] == "Gecikmiş").astype(float)
    df_tmp = df.assign(_gecikme=gecikme)
    ozet = (
        df_tmp.groupby(["ilgili_emtia", "tedarikci"], as_index=False)
        .agg(ort_fiyat=("birim_fiyat_tl", "mean"), gecikme_orani=("_gecikme", "mean"))
    )
    ozet["skor"] = ozet["ort_fiyat"] * (1.0 + ozet["gecikme_orani"] * 0.5)
    secilen: dict[str, str] = {}
    for emtia, grup in ozet.groupby("ilgili_emtia"):
        en_iyi = grup.sort_values("skor").iloc[0]
        secilen[str(emtia)] = str(en_iyi["tedarikci"])
    return secilen


def tedarik_planini_hesapla(
    piyasa: dict[str, Any],
    siparis_df: pd.DataFrame,
    piyasa_kaynak: str,
    siparis_kaynak: str,
    baz_kurlar: dict[str, float] | None = None,
) -> dict[str, Any]:
    """ajan2-isleme & ajan2-teslim: Piyasa verisi + sipariş havuzunu birleştirip tahsis planı üretir."""
    baz_kurlar = {**BAZ_KURLAR, **(baz_kurlar or {})}
    if any(k <= 0 for k in baz_kurlar.values()):
        raise ValueError("Baz kur sıfırdan büyük olmalı.")
    icerik = piyasa["icerik"]
    kur_haritasi = {k["para_birimi"]: k for k in icerik["kurlar"]}
    emtia_haritasi = {e["emtia_adi"]: e for e in icerik["emtialar"]}
    liman_haritasi = {l["liman_adi"]: l for l in icerik["liman_duyurulari"]}

    en_iyi_ted = en_iyi_tedarikci_haritasi(siparis_df)
    uretim_zamani = simdi_iso()

    usd_kur = float(kur_haritasi.get("USD", {}).get("satis", baz_kurlar["USD"]))
    eur_kur = float(kur_haritasi.get("EUR", {}).get("satis", baz_kurlar["EUR"]))

    plan_satirlari: list[dict[str, Any]] = []
    toplam_baz_tl = 0.0
    toplam_uyarlanmis_tl = 0.0
    doviz_toplam_tl = 0.0
    maks_kur_degisim = 0.0
    maks_emtia_sapma = 0.0

    for _, row in siparis_df.iterrows():
        para = str(row["para_birimi"])
        emtia = str(row["ilgili_emtia"])
        liman = str(row["teslimat_limani"])
        miktar = int(row["miktar"])
        baz_fiyat = float(row["birim_fiyat_tl"])
        baz_toplam = float(row["toplam_tutar_tl"])
        toplam_baz_tl += baz_toplam

        guncel_kur = float(kur_haritasi.get(para, {}).get("satis", baz_kurlar.get(para, 1.0)))
        baz_kur = baz_kurlar.get(para, 1.0)
        kur_degisim_pct = ((guncel_kur - baz_kur) / baz_kur) * 100.0 if para != "TRY" else 0.0
        kur_kaynak = kur_haritasi.get(para, {}).get("kaynak", siparis_kaynak)

        emtia_bilgi = emtia_haritasi.get(emtia, {})
        emtia_sapma_pct = float(emtia_bilgi.get("gunluk_degisim_yuzde", 0.0))
        emtia_kaynak = emtia_bilgi.get("kaynak", piyasa_kaynak)

        liman_bilgi = liman_haritasi.get(liman, {})
        liman_risk = float(liman_bilgi.get("risk_katsayisi", 1.0))
        liman_aksama = liman_bilgi.get("durum", "Normal") != "Normal" or liman_risk > 1.15
        liman_kaynak = liman_bilgi.get("kaynak", piyasa_kaynak)

        uyarlanmis_birim = round(
            baz_fiyat * (1.0 + kur_degisim_pct / 100.0) * (1.0 + emtia_sapma_pct / 100.0) * (1.0 + (liman_risk - 1.0) * 0.1),
            2,
        )
        uyarlanmis_toplam = round(uyarlanmis_birim * miktar, 2)
        toplam_uyarlanmis_tl += uyarlanmis_toplam

        if para != "TRY":
            doviz_toplam_tl += uyarlanmis_toplam

        maks_kur_degisim = max(maks_kur_degisim, abs(kur_degisim_pct))
        maks_emtia_sapma = max(maks_emtia_sapma, abs(emtia_sapma_pct))

        satir_kaynak = " + ".join(dict.fromkeys([siparis_kaynak, kur_kaynak, emtia_kaynak, liman_kaynak]))
        plan_satirlari.append(
            {
                "siparis_id": str(row["siparis_id"]),
                "tedarikci": str(row["tedarikci"]),
                "onerilen_tedarikci": en_iyi_ted.get(emtia, str(row["tedarikci"])),
                "ilgili_emtia": emtia,
                "teslimat_limani": liman,
                "para_birimi": para,
                "miktar": miktar,
                "birim_fiyat_tl": round(baz_fiyat, 2),
                "piyasa_uyarlanmis_birim_fiyat_tl": uyarlanmis_birim,
                "toplam_tutar_tl": uyarlanmis_toplam,
                "kur_degisim_yuzde": round(kur_degisim_pct, 2),
                "emtia_fiyat_sapma_yuzde": round(emtia_sapma_pct, 2),
                "liman_risk_katsayisi": round(liman_risk, 2),
                "liman_aksama_riski": bool(liman_aksama),
                "kaynak": satir_kaynak,
                "uretim_zamani": uretim_zamani,
            }
        )

    doviz_maruziyet = round(doviz_toplam_tl / toplam_uyarlanmis_tl, 4) if toplam_uyarlanmis_tl > 0 else 0.0
    kaynak_ozet = f"{siparis_kaynak} + {piyasa_kaynak}"

    return {
        "mesaj_id": f"msg-a2-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "gonderen": "ajan2",
        "alici": "ajan3",
        "asama": "teslim",
        "durum": "onay",
        "zaman": uretim_zamani,
        "uretim_zamani": uretim_zamani,
        "kaynak": kaynak_ozet,
        "referans_mesaj_id": piyasa["mesaj_id"],
        "icerik": {
            "ozet": {
                "toplam_siparis_sayisi": len(plan_satirlari),
                "toplam_baz_maliyet_tl": round(toplam_baz_tl, 2),
                "toplam_uyarlanmis_maliyet_tl": round(toplam_uyarlanmis_tl, 2),
                "doviz_maruziyet_orani": doviz_maruziyet,
                "referans_kur_usd_try": round(usd_kur, 4),
                "referans_kur_eur_try": round(eur_kur, 4),
                "maks_kur_degisim_yuzde": round(maks_kur_degisim, 2),
                "maks_emtia_sapma_yuzde": round(maks_emtia_sapma, 2),
                "kaynak": kaynak_ozet,
                "uretim_zamani": uretim_zamani,
            },
            "tedarik_plani": plan_satirlari,
        },
    }


def goreli_kaynak_yolu(yol: Path) -> str:
    kok = Path(__file__).resolve().parent.parent
    try:
        return yol.resolve().relative_to(kok).as_posix()
    except ValueError:
        return yol.name


def calistir(
    piyasa_yolu: Path,
    siparis_yolu: Path,
    cikti_yolu: Path,
    max_yas_saat: int = 72,
    baz_kurlar: dict[str, float] | None = None,
) -> dict[str, Any]:
    piyasa_kaynak = goreli_kaynak_yolu(piyasa_yolu)
    siparis_kaynak = goreli_kaynak_yolu(siparis_yolu)
    piyasa_veri = json.loads(piyasa_yolu.read_text(encoding="utf-8"))
    gecerli, red_zarfi = piyasa_girdisini_dogrula(
        piyasa_veri,
        kaynak_yol=piyasa_kaynak,
        max_yas_saat=max_yas_saat,
    )
    cikti_yolu.parent.mkdir(parents=True, exist_ok=True)
    if not gecerli and red_zarfi is not None:
        cikti_yolu.write_text(json.dumps(red_zarfi, ensure_ascii=False, indent=2), encoding="utf-8")
        return red_zarfi

    siparis_df = pd.read_csv(siparis_yolu, encoding="utf-8")
    eksik = [s for s in ZORUNLU_SIPARIS_SUTUNLARI if s not in siparis_df.columns]
    if eksik:
        raise ValueError(
            f"Sipariş CSV'sinde zorunlu sütun eksik: {', '.join(eksik)} ({siparis_yolu}). "
            "Dosyayı 'python src/siparis_ajan2_uret.py' ile üretin."
        )
    sonuc = tedarik_planini_hesapla(
        piyasa_veri,
        siparis_df,
        piyasa_kaynak=piyasa_kaynak,
        siparis_kaynak=siparis_kaynak,
        baz_kurlar=baz_kurlar,
    )
    cikti_yolu.write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")
    return sonuc


def main() -> int:
    kok = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Ajan 2: Piyasa ve Sipariş Optimizasyon Motoru")
    parser.add_argument("--piyasa", required=True, help="Ajan 1 JSON girdisi (runs/<oturum-id>/ajan1.json)")
    parser.add_argument("--siparisler", default=str(kok / "data" / "siparisler_ajan2.csv"), help="Sentetik sipariş CSV yolu")
    parser.add_argument("--cikti", help="Çıktı JSON yolu (varsayılan: piyasa dosyasının klasöründe ajan2.json)")
    parser.add_argument("--max-yas-saat", type=int, default=72, help="Bayat veri sınırı (saat)")
    parser.add_argument("--baz-usd", type=float, default=BAZ_KURLAR["USD"], help="USD baz (bütçe) kuru")
    parser.add_argument("--baz-eur", type=float, default=BAZ_KURLAR["EUR"], help="EUR baz (bütçe) kuru")
    args = parser.parse_args()
    if args.cikti is None:
        args.cikti = str(Path(args.piyasa).with_name("ajan2.json"))

    try:
        sonuc = calistir(Path(args.piyasa), Path(args.siparisler), Path(args.cikti), max_yas_saat=args.max_yas_saat,
                         baz_kurlar={"USD": args.baz_usd, "EUR": args.baz_eur})
    except ValueError as hata:
        print(f"[AJAN 2 HATA] {hata}", file=sys.stderr)
        return 1
    if sonuc["durum"] == "red":
        print(f"[AJAN 2 RED] İş geri gönderildi -> {args.cikti}")
        print(f"  Gerekçe: {sonuc['gerekce']}")
        return 0
    ozet = sonuc["icerik"]["ozet"]
    print(
        f"[AJAN 2 ONAY] {ozet['toplam_siparis_sayisi']} sipariş işlendi | "
        f"Uyarlanmış toplam: {ozet['toplam_uyarlanmis_maliyet_tl']:,.2f} TL -> {args.cikti}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
