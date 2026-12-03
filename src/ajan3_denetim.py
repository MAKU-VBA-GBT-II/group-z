#!/usr/bin/env python3
"""Ajan 3 (Risk Denetimi ve Nihai Yönetici Raporlama).

Üç aşamayı yürütür:
1. ajan3-alma: Ajan 2'den gelen tedarik tahsis planını şema ve izlenebilirlik açısından doğrular.
2. ajan3-isleme: Kur sıçraması (> %10), emtia sapması (> %15) ve liman aksama riskini denetler.
3. ajan3-teslim: İhlal varsa gerekçeli red zarfı döndürür; uygunsa onay JSON + Markdown raporu üretir.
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
    gerekce: str,
    sorunlu_alanlar: list[dict[str, Any]],
    kaynak: str,
) -> dict[str, Any]:
    return {
        "mesaj_id": f"red-a3-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "referans_mesaj_id": referans_mesaj_id or "bilinmiyor",
        "gonderen": "ajan3",
        "durum": "red",
        "hedef_ajan": "ajan2",
        "gerekce": gerekce,
        "sorunlu_alanlar": sorunlu_alanlar,
        "uretim_zamani": simdi_iso(),
        "kaynak": kaynak,
    }


def plan_girdisini_dogrula(veri: Any, kaynak_yol: str) -> tuple[bool, dict[str, Any] | None]:
    """ajan3-alma: Şema ve kaynak/zaman damgası kontrolü."""
    if not isinstance(veri, dict):
        return False, red_zarfi_olustur(
            "bilinmiyor",
            "Girdi geçerli bir JSON nesnesi değil.",
            [{"alan": "root", "beklenen": "JSON object", "gelen": type(veri).__name__}],
            kaynak_yol,
        )

    mesaj_id = str(veri.get("mesaj_id") or "").strip()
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
        plan = icerik.get("tedarik_plani")
        if not isinstance(ozet, dict) or not ozet.get("kaynak") or not ozet.get("uretim_zamani"):
            sorunlar.append(
                {
                    "alan": "icerik.ozet",
                    "beklenen": "kaynak ve uretim_zamani içeren ozet nesnesi",
                    "gelen": ozet,
                }
            )
        if not isinstance(plan, list) or len(plan) == 0:
            sorunlar.append(
                {
                    "alan": "icerik.tedarik_plani",
                    "beklenen": "en az 1 satırlı liste",
                    "gelen": plan,
                }
            )
        else:
            for idx, satir in enumerate(plan):
                if not str(satir.get("kaynak") or "").strip():
                    sorunlar.append(
                        {
                            "alan": f"icerik.tedarik_plani[{idx}].kaynak",
                            "beklenen": "dolu kaynak referansı",
                            "gelen": satir.get("kaynak"),
                            "siparis_id": satir.get("siparis_id"),
                        }
                    )
                if not str(satir.get("uretim_zamani") or "").strip():
                    sorunlar.append(
                        {
                            "alan": f"icerik.tedarik_plani[{idx}].uretim_zamani",
                            "beklenen": "ISO 8601 zaman damgası",
                            "gelen": satir.get("uretim_zamani"),
                            "siparis_id": satir.get("siparis_id"),
                        }
                    )

    if sorunlar:
        return False, red_zarfi_olustur(
            mesaj_id,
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
    """ajan3-isleme & ajan3-teslim: Risk eşiklerini denetler."""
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
            ihlal_listesi.append(
                {
                    "siparis_id": sid,
                    "alan": "kur_degisim_yuzde",
                    "beklenen": f"|değer| <= %{kur_esik:.1f}",
                    "gelen": kur_pct,
                }
            )
        if abs(emtia_pct) > emtia_esik:
            ihlal_listesi.append(
                {
                    "siparis_id": sid,
                    "alan": "emtia_fiyat_sapma_yuzde",
                    "beklenen": f"|değer| <= %{emtia_esik:.1f}",
                    "gelen": emtia_pct,
                }
            )
        if liman_aksama or liman_risk >= 1.5:
            ihlal_listesi.append(
                {
                    "siparis_id": sid,
                    "alan": "liman_aksama_riski",
                    "beklenen": "false (risk_katsayisi < 1.5)",
                    "gelen": f"aksama={liman_aksama}, katsayi={liman_risk}",
                }
            )

    if ihlal_listesi:
        ozet_nedenler = sorted({i["alan"] for i in ihlal_listesi})
        gerekce = (
            f"Risk denetim eşikleri aşıldı ({len(ihlal_listesi)} ihlal; "
            f"tetiklenen kurallar: {', '.join(ozet_nedenler)}). "
            "Tedarik planı revizyon için Ajan 2'ye iade edildi."
        )
        return red_zarfi_olustur(veri["mesaj_id"], gerekce, ihlal_listesi, kaynak_yol)

    emtia_dagilimi: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"adet": 0, "toplam_tl": 0.0, "kaynaklar": set(), "zamanlar": set()}
    )
    tedarikci_dagilimi: dict[str, int] = defaultdict(int)
    tedarikci_iz: dict[str, dict[str, set[str]]] = defaultdict(lambda: {"kaynaklar": set(), "zamanlar": set()})
    kaynaklar = set()

    for satir in plan:
        e = satir["ilgili_emtia"]
        emtia_dagilimi[e]["adet"] += 1
        emtia_dagilimi[e]["toplam_tl"] += float(satir["toplam_tutar_tl"])
        emtia_dagilimi[e]["kaynaklar"].add(str(satir["kaynak"]))
        emtia_dagilimi[e]["zamanlar"].add(str(satir["uretim_zamani"]))
        ted = satir["onerilen_tedarikci"]
        tedarikci_dagilimi[ted] += 1
        tedarikci_iz[ted]["kaynaklar"].add(str(satir["kaynak"]))
        tedarikci_iz[ted]["zamanlar"].add(str(satir["uretim_zamani"]))
        kaynaklar.add(satir["kaynak"])

    uretim_zamani = simdi_iso()
    return {
        "mesaj_id": f"msg-a3-onay-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "referans_mesaj_id": veri["mesaj_id"],
        "gonderen": "ajan3",
        "alici": "cekirdek",
        "asama": "teslim",
        "durum": "onay",
        "uretim_zamani": uretim_zamani,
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
            "emtia_ozeti": {
                k: {
                    "adet": v["adet"],
                    "toplam_tl": round(v["toplam_tl"], 2),
                    "kaynak": ", ".join(sorted(v["kaynaklar"])),
                    "uretim_zamani": max(v["zamanlar"]),
                }
                for k, v in sorted(emtia_dagilimi.items())
            },
            "onerilen_tedarikci_dagilimi": dict(sorted(tedarikci_dagilimi.items())),
            "onerilen_tedarikci_iz": {
                k: {
                    "kaynak": ", ".join(sorted(v["kaynaklar"])),
                    "uretim_zamani": max(v["zamanlar"]),
                }
                for k, v in sorted(tedarikci_iz.items())
            },
            "kaynak": ozet["kaynak"],
            "uretim_zamani": uretim_zamani,
        },
    }


def markdown_raporu_olustur(onay_cikti: dict[str, Any]) -> str:
    sonuc = onay_cikti["sonuc"]
    ozet = sonuc["ozet"]
    kurallar = onay_cikti["denetim_kurallari"]
    ozet_kaynak = ozet["kaynak"]
    ozet_zaman = ozet["uretim_zamani"]
    rapor_kaynak = onay_cikti["kaynak"]
    rapor_zaman = onay_cikti["uretim_zamani"]
    tedarikci_iz = sonuc.get("onerilen_tedarikci_iz", {})

    satirlar = [
        "# Yönetici Tedarik Risk Denetim Raporu (Ajan 3)",
        "",
        f"- **Rapor Kimliği:** `{onay_cikti['mesaj_id']}`",
        f"- **Referans Plan:** `{onay_cikti['referans_mesaj_id']}`",
        f"- **Denetim Durumu:** **ONAYLANDI** ({sonuc['risk_durumu']})",
        f"- **Üretim Zamanı:** `{rapor_zaman}`",
        f"- **Veri Kaynağı:** `{sonuc['kaynak']}` (Denetim girdisi: `{rapor_kaynak}`)",
        "",
        "## 1. Maliyet ve Kur Maruziyeti Özeti",
        "",
        "| Gösterge | Değer | Kaynak | Zaman |",
        "|---|---|---|---|",
        f"| Denetlenen Sipariş Sayısı | {sonuc['toplam_denetlenen_siparis']} | `{rapor_kaynak}` | `{rapor_zaman}` |",
        f"| Baz Maliyet Toplamı (TL) | {ozet['toplam_baz_maliyet_tl']:,.2f} TL | `{ozet_kaynak}` | `{ozet_zaman}` |",
        f"| Piyasa Uyarlanmış Maliyet (TL) | {ozet['toplam_uyarlanmis_maliyet_tl']:,.2f} TL | `{ozet_kaynak}` | `{ozet_zaman}` |",
        f"| Döviz Maruziyet Oranı | %{ozet['doviz_maruziyet_orani'] * 100:.2f} | `{ozet_kaynak}` | `{ozet_zaman}` |",
        f"| Referans USD/TRY · EUR/TRY | {ozet['referans_kur_usd_try']} · {ozet['referans_kur_eur_try']} | `{ozet_kaynak}` | `{ozet_zaman}` |",
        f"| Maks. Kur Değişimi (Eşik: ±%{kurallar['kur_sicrama_esik_yuzde']}) | %{ozet['maks_kur_degisim_yuzde']} | `{rapor_kaynak}` | `{rapor_zaman}` |",
        f"| Maks. Emtia Sapması (Eşik: ±%{kurallar['emtia_sapma_esik_yuzde']}) | %{ozet['maks_emtia_sapma_yuzde']} | `{rapor_kaynak}` | `{rapor_zaman}` |",
        "",
        "## 2. Emtia Bazlı Harcama Dağılımı",
        "",
        "| Emtia | Sipariş Adedi | Uyarlanmış Toplam (TL) | Kaynak | Zaman |",
        "|---|---:|---:|---|---|",
    ]
    for emtia, bilgi in sonuc["emtia_ozeti"].items():
        e_kaynak = bilgi.get("kaynak", ozet_kaynak)
        e_zaman = bilgi.get("uretim_zamani", ozet_zaman)
        satirlar.append(
            f"| {emtia} | {bilgi['adet']} | {bilgi['toplam_tl']:,.2f} | `{e_kaynak}` | `{e_zaman}` |"
        )

    satirlar.extend([
        "",
        "## 3. Önerilen Tedarikçi Tahsis Dağılımı",
        "",
        "| Önerilen Tedarikçi | Atanan Sipariş Sayısı | Kaynak | Zaman |",
        "|---|---:|---|---|",
    ])
    for ted, adet in sonuc["onerilen_tedarikci_dagilimi"].items():
        t_iz = tedarikci_iz.get(ted, {})
        t_kaynak = t_iz.get("kaynak", ozet_kaynak)
        t_zaman = t_iz.get("uretim_zamani", ozet_zaman)
        satirlar.append(f"| {ted} | {adet} | `{t_kaynak}` | `{t_zaman}` |")

    satirlar.extend([
        "",
        "## 4. Yönetici Tavsiyesi",
        "",
        f"- Döviz kuru ve emtia sapmaları belirlenen risk eşiklerinin altında kaldığından plan satın alma onayına uygundur (Kaynak: `{rapor_kaynak}`, Zaman: `{rapor_zaman}`).",
        f"- Döviz maruziyeti yüksek kalemlerde önerilen düşük gecikmeli tedarikçilere öncelik verilmesi tavsiye edilir (Kaynak: `{ozet_kaynak}`, Zaman: `{ozet_zaman}`).",
        "",
    ])
    return "\n".join(satirlar)


def goreli_kaynak_yolu(yol: Path) -> str:
    kok = Path(__file__).resolve().parent.parent
    try:
        return yol.resolve().relative_to(kok).as_posix()
    except ValueError:
        return f"data/{yol.name}"


def calistir(
    girdi_yolu: Path,
    cikti_yolu: Path,
    rapor_yolu: Path | None,
    kur_esik: float = 10.0,
    emtia_esik: float = 15.0,
) -> dict[str, Any]:
    kaynak_str = goreli_kaynak_yolu(girdi_yolu)
    veri = json.loads(girdi_yolu.read_text(encoding="utf-8"))

    gecerli, red_zarfi = plan_girdisini_dogrula(veri, kaynak_str)
    if not gecerli and red_zarfi is not None:
        sonuc = red_zarfi
    else:
        sonuc = denetim_calistir(veri, kaynak_str, kur_esik=kur_esik, emtia_esik=emtia_esik)

    cikti_yolu.parent.mkdir(parents=True, exist_ok=True)
    cikti_yolu.write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")

    if sonuc["durum"] == "onay" and rapor_yolu is not None:
        rapor_yolu.parent.mkdir(parents=True, exist_ok=True)
        rapor_yolu.write_text(markdown_raporu_olustur(sonuc), encoding="utf-8")

    return sonuc


def main() -> int:
    kok = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Ajan 3: Tedarik Risk Denetim Motoru")
    parser.add_argument("--girdi", default=str(kok / "data" / "ajan2_cikti.json"), help="Ajan 2 JSON girdisi")
    parser.add_argument("--cikti", default=str(kok / "data" / "ajan3_onay_cikti.json"), help="Denetim JSON çıktısı")
    parser.add_argument("--rapor", default=str(kok / "reports" / "ajan3_onay_raporu.md"), help="Onaylı Markdown raporu yolu")
    parser.add_argument("--kur-esik", type=float, default=10.0, help="Kur sıçrama eşiği (%%)")
    parser.add_argument("--emtia-esik", type=float, default=15.0, help="Emtia sapma eşiği (%%)")
    args = parser.parse_args()

    rapor_yol = Path(args.rapor) if args.rapor else None
    sonuc = calistir(
        Path(args.girdi),
        Path(args.cikti),
        rapor_yol,
        kur_esik=args.kur_esik,
        emtia_esik=args.emtia_esik,
    )
    if sonuc["durum"] == "red":
        print(f"[AJAN 3 RED] Plan reddedildi -> {args.cikti}")
        print(f"  Hedef: {sonuc['hedef_ajan']} | Gerekçe: {sonuc['gerekce']}")
        return 0
    print(f"[AJAN 3 ONAY] Denetim geçti -> {args.cikti} & {args.rapor}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
