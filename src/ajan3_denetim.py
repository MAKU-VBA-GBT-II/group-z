#!/usr/bin/env python3
"""Ajan 3 (Risk Denetimi ve Nihai Yönetici Raporlama).

Duyuru 12 ve Issue #49 uyumlu sürüm.
"""

from __future__ import annotations
import csv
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

def toplam_kontrolu(plan: list[dict[str, Any]], ozet: dict[str, Any]) -> list[dict[str, Any]]:
    """#106: özetteki toplamları sipariş satırlarından yeniden hesaplar.

    toplam_tutar_tl uyarlanmış tutardır; baz tutar miktar x birim_fiyat_tl'dir.
    Gerekli alanları taşımayan satır varsa ilgili kontrol yapılmaz.
    """
    hesaplar = (
        ("toplam_uyarlanmis_maliyet_tl", ("toplam_tutar_tl",), lambda s: float(s["toplam_tutar_tl"])),
        ("toplam_baz_maliyet_tl", ("miktar", "birim_fiyat_tl"),
         lambda s: float(s["miktar"]) * float(s["birim_fiyat_tl"])),
    )
    sorunlar = []
    for alan, gerekli, hesapla in hesaplar:
        if alan not in ozet or not plan or any(k not in s for s in plan for k in gerekli):
            continue
        beklenen = round(sum(hesapla(s) for s in plan), 2)
        if round(abs(float(ozet[alan]) - beklenen), 2) > 0.01:
            sorunlar.append({"alan": f"icerik.ozet.{alan}", "beklenen": beklenen, "gelen": ozet[alan]})
    return sorunlar


def denetim_calistir(
    veri: dict[str, Any],
    kaynak_yol: str,
    kur_esik: float = 10.0,
    emtia_esik: float = 15.0,
) -> dict[str, Any]:
    plan = veri["icerik"]["tedarik_plani"]
    ozet = veri["icerik"]["ozet"]
    ihlal_listesi: list[dict[str, Any]] = []

    toplam_sorunlari = toplam_kontrolu(plan, ozet)
    if toplam_sorunlari:
        return red_zarfi_olustur(
            veri["mesaj_id"], veri["gonderen"], "ajan2",
            "Özet toplamları sipariş satırlarıyla uyuşmuyor.",
            toplam_sorunlari,
            kaynak_yol,
        )

    # Dinamik tablo verileri için hazırlık
    emtia_toplamlar = defaultdict(float)
    tedarikci_dagilimi = defaultdict(float)
    toplam_maliyet = 0.0

    for satir in plan:
        sid = satir.get("siparis_id", "bilinmiyor")
        kur_pct = float(satir.get("kur_degisim_yuzde", 0.0))
        emtia_pct = float(satir.get("emtia_fiyat_sapma_yuzde", 0.0))
        liman_risk = float(satir.get("liman_risk_katsayisi", 1.0))
        liman_aksama = bool(satir.get("liman_aksama_riski", False))
        tutar = float(satir.get("toplam_tutar_tl", 0.0))
        emtia = satir.get("ilgili_emtia", "Diğer")
        tedarikci = satir.get("onerilen_tedarikci", "Bilinmiyor")

        emtia_toplamlar[emtia] += tutar
        tedarikci_dagilimi[tedarikci] += tutar
        toplam_maliyet += tutar

        if abs(kur_pct) > kur_esik:
            ihlal_listesi.append({"siparis_id": sid, "siparis_no": sid, "alan": "kur_degisim_yuzde", "beklenen": f"<= %{kur_esik}", "gelen": kur_pct, "neden": f"Kur degisimi esigi asildi (%{kur_pct} > %{kur_esik})", "etki_tl": round(float(satir.get("uyarlanmis_maliyet_tl", tutar)) - tutar, 2), "oneri": "Kur riskini hedge et veya tedarik planini gozden gecir."})
        if abs(emtia_pct) > emtia_esik:
            ihlal_listesi.append({"siparis_id": sid, "siparis_no": sid, "alan": "emtia_fiyat_sapma_yuzde", "beklenen": f"<= %{emtia_esik}", "gelen": emtia_pct, "neden": f"Emtia fiyat sapmasi esigi asildi (%{emtia_pct} > %{emtia_esik})", "etki_tl": round(float(satir.get("uyarlanmis_maliyet_tl", tutar)) - tutar, 2), "oneri": "Alternatif tedarikci veya sabit fiyatli sozlesme degerlendir."})
        if liman_aksama or liman_risk >= 1.5:
            ihlal_listesi.append({"siparis_id": sid, "siparis_no": sid, "alan": "liman_aksama_riski", "beklenen": "risk < 1.5", "gelen": f"{liman_risk}", "neden": f"Liman aksama riski yuksek ({liman_risk} >= 1.5); finansal etki dogrudan hesaplanamiyor", "etki_tl": None, "oneri": "Alternatif liman veya guvenlik stogu planla."})

    # Dinamik tablolar
    emtia_ozeti = [
        {"emtia": k, "tutar_tl": v, "pay_yuzde": (v / toplam_maliyet * 100) if toplam_maliyet > 0 else 0}
        for k, v in emtia_toplamlar.items()
    ]
    onerilen_tedarikci_dagilimi = [
        {"tedarikci": k, "tutar_tl": v, "pay_yuzde": (v / toplam_maliyet * 100) if toplam_maliyet > 0 else 0}
        for k, v in tedarikci_dagilimi.items()
    ]

    zaman = simdi_iso()
    # Onay Çıktısı - Issue #77: sonuc -> icerik
    return {
        "mesaj_id": f"msg-a3-onay-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "referans_mesaj_id": veri["mesaj_id"],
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
        "icerik": {
            "uyarilar": ihlal_listesi,
            "toplam_denetlenen_siparis": len(plan),
            "ihlal_sayisi": len(ihlal_listesi),
            "risk_durumu": "yuksek" if len(ihlal_listesi) >= 3 else ("orta" if len(ihlal_listesi) >= 1 else "dusuk"),
            "ozet": ozet,
            "emtia_ozeti": emtia_ozeti,
            "onerilen_tedarikci_dagilimi": onerilen_tedarikci_dagilimi,
            "kaynak": ozet.get("kaynak", "bilinmiyor"),
            "zaman": zaman,
        },
    }

def markdown_raporu_olustur(onay_cikti: dict[str, Any]) -> str:
    icerik = onay_cikti["icerik"]
    ozet = icerik["ozet"]
    
    uyarilar = icerik.get("uyarilar", [])
    if uyarilar:
        uyari_blok = "\n".join([f"- **{u.get('siparis_no', u.get('siparis_id', '-'))}:** {u.get('neden', u.get('alan', '-'))} (Öneri: {u.get('oneri', '-')})" for u in uyarilar])
    else:
        uyari_blok = "- Risk esigi asimi / uyari bulunmamaktadir."
    
    emtia_tablo = "| Emtia | Tutar (TL) | Pay (%) |\n|---|---|---|\n"
    for e in icerik.get("emtia_ozeti", []):
        emtia_tablo += f"| {e['emtia']} | {e['tutar_tl']:,.2f} | %{e['pay_yuzde']:.1f} |\n"

    tedarikci_tablo = "| Tedarikçi | Tutar (TL) | Pay (%) |\n|---|---|---|\n"
    for t in icerik.get("onerilen_tedarikci_dagilimi", []):
        tedarikci_tablo += f"| {t['tedarikci']} | {t['tutar_tl']:,.2f} | %{t['pay_yuzde']:.1f} |\n"

    return f"""# Yönetici Tedarik Risk Denetim Raporu (Ajan 3)

## Risk Uyarilari
{uyari_blok}

- **Rapor Kimliği:** `{onay_cikti['mesaj_id']}`
- **Denetim Durumu:** **ONAYLANDI**
- **Kaynak:** `{icerik.get('kaynak', 'Bilinmiyor')}`
- **Raporlama Zamanı:** `{onay_cikti['zaman']}`

## 1. Maliyet Özeti
- Toplam Baz Maliyet: {ozet.get('toplam_baz_maliyet_tl', 0):,.2f} TL
- Toplam Uyarlanmış Maliyet: {ozet.get('toplam_uyarlanmis_maliyet_tl', 0):,.2f} TL
- Döviz Maruziyet Oranı: %{ozet.get('doviz_maruziyet_orani', 0) * 100:.2f}



## 2. Emtia Kırılımı
{emtia_tablo}

## 3. Tedarikçi Dağılımı
{tedarikci_tablo}

---
*Bu rapor Ajan 3 tarafından otomatik olarak üretilmiştir.*
*Kaynak: {icerik.get('kaynak')} | Zaman: {icerik.get('zaman')}*
"""

def capraz_dogrulama(
    a2_veri: dict[str, Any],
    a1_path: str | None,
    csv_path: str | None
) -> tuple[bool, dict[str, Any] | None]:
    if not a1_path or not csv_path:
        return True, None # Opsiyonel doğrulama

    try:
        a2_ozet = a2_veri["icerik"]["ozet"]
        a2_plan = a2_veri["icerik"]["tedarik_plani"]
        
        # Ajan 1 JSON Yükle
        with open(a1_path, "r", encoding="utf-8") as f:
            a1_veri = json.load(f)
        
        # CSV Yükle (Basit satır sayımı ve toplam tutar)
        csv_satirlar = Path(csv_path).read_text(encoding="utf-8").splitlines()
        csv_baslik = csv_satirlar[0].split(",")
        tutar_idx = csv_baslik.index("toplam_tutar_tl")
        csv_toplam_tutar = 0.0
        for satir in csv_satirlar[1:]:
            if satir.strip():
                csv_toplam_tutar += float(satir.split(",")[tutar_idx])
        
        sorunlar = []
        
        # 1. Sipariş Sayısı (CSV vs Ajan 2 Planı)
        # CSV'de başlık dahil değilse: len(csv_satirlar) - 1
        csv_sip_sayisi = len([s for s in csv_satirlar[1:] if s.strip()])
        if csv_sip_sayisi != len(a2_plan):
            sorunlar.append({
                "alan": "siparis_sayisi",
                "beklenen": csv_sip_sayisi,
                "gelen": len(a2_plan)
            })

        # 2. Toplam Baz Maliyet
        if abs(csv_toplam_tutar - a2_ozet["toplam_baz_maliyet_tl"]) > 1.0:
            sorunlar.append({
                "alan": "toplam_baz_maliyet_tl",
                "beklenen": csv_toplam_tutar,
                "gelen": a2_ozet["toplam_baz_maliyet_tl"]
            })

        # 3. Kurlar (Ajan 1 vs Ajan 2)
        # Ajan 1 kurlarini icerik.kurlar listesinden (veya fallback olarak icerik.ozet) oku
        a1_icerik = a1_veri.get("icerik", a1_veri)
        a1_ozet = a1_icerik.get("ozet", {})
        a1_kurlar = {}
        for k in a1_icerik.get("kurlar", []):
            if isinstance(k, dict) and "para_birimi" in k and "satis" in k:
                a1_kurlar[k["para_birimi"].upper() + "/TRY"] = float(k["satis"])

        # 2b. Satir bazli fiyat, eksik/bozuk satir ve emtia/liman/para birimi kontrolu
        csv_reader = csv.DictReader(Path(csv_path).read_text(encoding="utf-8").splitlines())
        csv_rows = list(csv_reader)
        a1_icerik = a1_veri.get("icerik", a1_veri)
        a1_kayitlar = a1_icerik.get("kayitlar") or a1_icerik.get("siparisler") or []
        a1_by_id = {
            str(r.get("siparis_id") or r.get("id")): r
            for r in a1_kayitlar
            if isinstance(r, dict) and (r.get("siparis_id") or r.get("id"))
        }

        satir_bazli_uyarlanmis_toplam = 0.0
        for idx, satir_dict in enumerate(csv_rows, start=2):
            sid = str(satir_dict.get("siparis_id") or "").strip()
            miktar_raw = satir_dict.get("miktar")
            birim_raw = satir_dict.get("birim_fiyat_tl")
            emtia_csv = (satir_dict.get("urun_kategorisi") or satir_dict.get("emtia") or "").strip().lower()
            liman_csv = (satir_dict.get("depo_bolgesi") or satir_dict.get("liman") or "").strip().lower()
            para_csv = (satir_dict.get("para_birimi") or "TRY").strip().upper()

            if not sid or miktar_raw in (None, "") or birim_raw in (None, ""):
                sorunlar.append({"alan": f"csv_satir_{idx}", "beklenen": "tam siparis/miktar/fiyat", "gelen": satir_dict})
                continue

            try:
                miktar = float(miktar_raw)
                birim_fiyat = float(birim_raw)
            except (TypeError, ValueError):
                sorunlar.append({"alan": f"csv_satir_{idx}_sayisal", "beklenen": "sayisal miktar/fiyat", "gelen": satir_dict})
                continue

            satir_bazli_uyarlanmis_toplam += miktar * birim_fiyat

            if a1_by_id and sid in a1_by_id:
                a1_row = a1_by_id[sid]
                emtia_a1 = str(a1_row.get("urun_kategorisi") or a1_row.get("emtia") or emtia_csv).strip().lower()
                liman_a1 = str(a1_row.get("depo_bolgesi") or a1_row.get("liman") or liman_csv).strip().lower()
                para_a1 = str(a1_row.get("para_birimi") or para_csv).strip().upper()
                if emtia_csv and emtia_a1 and emtia_csv != emtia_a1:
                    sorunlar.append({"alan": f"{sid}.emtia", "beklenen": emtia_a1, "gelen": emtia_csv})
                if liman_csv and liman_a1 and liman_csv != liman_a1:
                    sorunlar.append({"alan": f"{sid}.liman", "beklenen": liman_a1, "gelen": liman_csv})
                if para_csv != para_a1:
                    sorunlar.append({"alan": f"{sid}.para_birimi", "beklenen": para_a1, "gelen": para_csv})

        plan_uyarlanmis = a2_ozet.get("toplam_uyarlanmis_maliyet_tl")
        if plan_uyarlanmis is not None and csv_rows:
            try:
                if abs(float(plan_uyarlanmis) - satir_bazli_uyarlanmis_toplam) > 1.0:
                    sorunlar.append({
                        "alan": "toplam_uyarlanmis_maliyet_tl",
                        "beklenen": satir_bazli_uyarlanmis_toplam,
                        "gelen": plan_uyarlanmis,
                    })
            except (TypeError, ValueError):
                sorunlar.append({"alan": "toplam_uyarlanmis_maliyet_tl", "beklenen": "sayisal", "gelen": plan_uyarlanmis})

        kur_eslesme = [
            ("referans_kur_usd_try", "USD/TRY"),
            ("referans_kur_eur_try", "EUR/TRY"),
        ]
        for kur_alan, cift in kur_eslesme:
            a1_kur = a1_kurlar.get(cift, a1_ozet.get(kur_alan))
            a2_kur = a2_ozet.get(kur_alan)
            if a1_kur is None:
                sorunlar.append({
                    "alan": kur_alan,
                    "beklenen": f"{cift} kuru Ajan 1 ciktisinda bulunmali",
                    "gelen": None
                })
            elif a2_kur is None:
                sorunlar.append({
                    "alan": kur_alan,
                    "beklenen": a1_kur,
                    "gelen": None,
                })
            else:
                try:
                    kur_fark = abs(float(a1_kur) - float(a2_kur))
                except (TypeError, ValueError):
                    sorunlar.append({
                        "alan": kur_alan,
                        "beklenen": f"sayisal kur ({a1_kur})",
                        "gelen": a2_kur,
                    })
                else:
                    if kur_fark > 0.0001:
                        sorunlar.append({
                            "alan": kur_alan,
                            "beklenen": a1_kur,
                            "gelen": a2_kur,
                        })

        if sorunlar:
            return False, red_zarfi_olustur(
                a2_veri["mesaj_id"], a2_veri["gonderen"], "ajan2",
                "Çapraz doğrulama tutarsızlığı: Ajan 1 ve CSV verileri Ajan 2 planı ile uyuşmuyor.",
                sorunlar,
                f"{a1_path}, {csv_path}"
            )

    except Exception as e:
        _a2 = a2_veri if isinstance(a2_veri, dict) else {}
        return False, red_zarfi_olustur(
            _a2.get("mesaj_id", "bilinmiyor"), _a2.get("gonderen", "ajan2"), "ajan2",
            f"Çapraz doğrulama sırasında hata oluştu: {str(e)}",
            [{"alan": "sistem", "hata": str(e)}],
            f"{a1_path}, {csv_path}"
        )
    
    return True, None

def main():
    kok = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser()
    parser.add_argument("--girdi", required=True)
    parser.add_argument("--ajan1", help="Doğrulama için Ajan 1 JSON dosyası")
    parser.add_argument("--siparisler", help="Doğrulama için sipariş CSV dosyası")
    parser.add_argument("--cikti", default=str(kok / "data" / "ajan3_onay_cikti.json"))
    parser.add_argument("--rapor", default=str(kok / "reports" / "ajan3_onay_raporu.md"))
    args = parser.parse_args()

    if not Path(args.girdi).exists():
        print(f"Girdi bulunamadı: {args.girdi}")
        return

    veri = json.loads(Path(args.girdi).read_text(encoding="utf-8"))
    
    # 1. Şema Doğrulama
    gecerli, red = plan_girdisini_dogrula(veri, args.girdi)
    if not gecerli:
        sonuc = red
    else:
        # 2. Çapraz Doğrulama (#79)
        dogrulanmis, c_red = capraz_dogrulama(veri, args.ajan1, args.siparisler)
        if not dogrulanmis:
            sonuc = c_red
        else:
            # 3. Risk Denetimi
            sonuc = denetim_calistir(veri, args.girdi)

    Path(args.cikti).write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")
    if sonuc["durum"] == "onay":
        Path(args.rapor).parent.mkdir(parents=True, exist_ok=True)
        Path(args.rapor).write_text(markdown_raporu_olustur(sonuc), encoding="utf-8")
        print(f"Onay verildi: {args.cikti}")
    else:
        print(f"Reddedildi: {args.cikti}")

if __name__ == "__main__":
    main()
