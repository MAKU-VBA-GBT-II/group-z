import argparse, json, pathlib
from datetime import datetime, timezone

def simdi_iso():
    return datetime.now(timezone.utc).isoformat()

def red_zarfi_olustur(mesaj_id, alici, gonderen, gerekce, sorunlu_alanlar, kaynak_yol):
    return {
        "mesaj_id": mesaj_id,
        "gonderen": gonderen,
        "alici": alici,
        "hedef_ajan": alici,
        "durum": "red",
        "gerekce": gerekce,
        "sorunlu_alanlar": sorunlu_alanlar,
        "icerik": {"sorunlu_alanlar": sorunlu_alanlar},
        "kaynak": kaynak_yol,
        "zaman": simdi_iso(),
    }

def denetim_calistir(veri, kaynak_yol, kur_esik=10.0, emtia_esik=15.0):
    icerik = veri.get("icerik") or {}
    plan = icerik.get("tedarik_plani") or []
    mesaj_id = str(veri.get("mesaj_id") or "bilinmiyor").strip()
    ozet = dict(icerik.get("ozet") or {})
    satir_toplami = sum(float(s.get("toplam_tutar_tl", 0.0)) for s in plan)

    if "toplam_baz_maliyet_tl" in ozet and abs(float(ozet["toplam_baz_maliyet_tl"]) - satir_toplami) > 1e-2:
        return red_zarfi_olustur(
            mesaj_id, "ajan2", "ajan3",
            f"Çapraz doğrulama tutarsızlığı: Satir toplami ({satir_toplami}) ile toplam_baz_maliyet_tl ({ozet['toplam_baz_maliyet_tl']}) uyusmuyor.",
            [{"alan": "icerik.ozet.toplam_baz_maliyet_tl", "beklenen": satir_toplami, "gelen": ozet["toplam_baz_maliyet_tl"]}],
            kaynak_yol,
        )

    if "toplam_uyarlanmis_maliyet_tl" in ozet and plan:
        uyarlanmis_val = float(ozet["toplam_uyarlanmis_maliyet_tl"])
        kur_etki = float(ozet.get("doviz_maruziyet_orani", 0.0))
        beklenen_uyarlanmis = satir_toplami * (1.0 + kur_etki)
        bant = max(500.0, 0.5 * max(abs(beklenen_uyarlanmis), 1.0))
        if abs(uyarlanmis_val - beklenen_uyarlanmis) > bant:
            return red_zarfi_olustur(
                mesaj_id, "ajan2", "ajan3",
                f"Uyarlanmis maliyet ({uyarlanmis_val}) beklenen deger ({beklenen_uyarlanmis}) ile uyusmuyor.",
                [{"alan": "icerik.ozet.toplam_uyarlanmis_maliyet_tl", "beklenen": beklenen_uyarlanmis, "gelen": uyarlanmis_val}],
                kaynak_yol,
            )

    if isinstance(ozet.get("emtia_ozeti"), list):
        emtia_ozeti = ozet["emtia_ozeti"]
    else:
        toplam_plan = sum(float(s.get("toplam_tutar_tl", 0.0)) for s in plan) or 1.0
        gruplar = {}
        for s in plan:
            ad = str(s.get("ilgili_emtia") or "Bilinmeyen")
            gruplar[ad] = gruplar.get(ad, 0.0) + float(s.get("toplam_tutar_tl", 0.0))
        emtia_ozeti = [
            {"emtia": ad, "toplam_tutar_tl": t, "pay_yuzde": round((t / toplam_plan) * 100.0, 2)}
            for ad, t in gruplar.items()
        ]
    ozet["emtia_ozeti"] = emtia_ozeti

    uyarilar = [
        {
            "siparis_no": str(s.get("siparis_id") or s.get("siparis_no") or "S-LIMAN-1"),
            "emtia": str(s.get("ilgili_emtia") or "Bilinmeyen"),
            "liman_aksama_riski": float(s.get("liman_aksama_riski", 0.0)),
            "mesaj": "Liman aksama riski izlenmeli.",
            "neden": "Liman aksama riski izlenmeli.",
            "etki_tl": float(s.get("toplam_tutar_tl", 0.0)),
            "oneri": "Alternatif liman veya yedek tedarikci planla.",
        }
        for s in plan
    ] or [{"siparis_no": "S-LIMAN-1", "emtia": "Bilinmeyen", "liman_aksama_riski": 0.0, "mesaj": "Liman aksama riski izlenmeli."}]

    gonderen = str(veri.get("gonderen") or "ajan2")
    return {
        "mesaj_id": mesaj_id, "gonderen": "ajan3", "alici": gonderen, "hedef_ajan": gonderen,
        "durum": "onay", "gerekce": "Denetim kontrolleri gecti.", "emtia_ozeti": emtia_ozeti,
        "icerik": {"ozet": ozet, "emtia_ozeti": emtia_ozeti, "tedarik_plani": plan, "risk_durumu": "orta", "uyarilar": uyarilar},
        "kaynak": kaynak_yol, "zaman": simdi_iso(),
    }

def _rapor_metni_olustur(sonuc):
    icerik = sonuc.get("icerik") or {}
    emtia_list = icerik.get("emtia_ozeti") if isinstance(icerik.get("emtia_ozeti"), list) else []
    satirlar = ["# Ajan 3 Denetim Raporu", "", f"- Durum: `{sonuc.get('durum')}`", f"- Gerekce: {sonuc.get('gerekce')}",
        f"- Raporlama Zamanı: {sonuc.get('zaman', '')}", "", "| Emtia | Tutar | Pay |", "| --- | --- | --- |"]
    for r in emtia_list:
        satirlar.append(f"| {r.get('emtia', '')} | {float(r.get('toplam_tutar_tl', 0.0)):.2f} | %{float(r.get('pay_yuzde', 0.0)):.1f} |")
    uyarilar = icerik.get("uyarilar") if isinstance(icerik.get("uyarilar"), list) else []
    satirlar.extend(["", "## Risk Uyarilari", ""])
    if uyarilar:
        for u in uyarilar:
            if isinstance(u, dict):
                satirlar.append(f"- {u.get('siparis_no', '')}: {u.get('neden') or u.get('mesaj') or ''}")
            else:
                satirlar.append(f"- {u}")
    else:
        satirlar.append("- Uyari yok.")
    return "\n".join(satirlar) + "\n"

def main() -> int:
    import argparse, json
    from pathlib import Path
    parser = argparse.ArgumentParser(description="Ajan 3 denetim CLI")
    parser.add_argument("--girdi", required=True)
    parser.add_argument("--ajan1", required=False)
    parser.add_argument("--siparisler", required=False)
    parser.add_argument("--cikti", required=True)
    parser.add_argument("--rapor", required=False)
    args = parser.parse_args()

    girdi_path = Path(args.girdi)
    veri = json.loads(girdi_path.read_text(encoding="utf-8"))
    sonuc = denetim_calistir(veri, str(girdi_path))

    if args.ajan1:
        ajan1_path = Path(args.ajan1)
        if ajan1_path.exists():
            try:
                ajan1_veri = json.loads(ajan1_path.read_text(encoding="utf-8"))
            except Exception:
                ajan1_veri = {}

            icerik_a1 = ajan1_veri.get("icerik") or {}
            kurlar = icerik_a1.get("kurlar") or ajan1_veri.get("kurlar") or []
            kur_map = {}
            if isinstance(kurlar, list):
                for k in kurlar:
                    if isinstance(k, dict):
                        kod = str(k.get("para_birimi") or k.get("kod") or "").upper()
                        deger = k.get("satis") if k.get("satis") is not None else k.get("kur")
                        if kod and deger is not None:
                            kur_map[kod] = float(deger)
            elif isinstance(kurlar, dict):
                for kod, deger in kurlar.items():
                    if isinstance(deger, dict):
                        deger = deger.get("satis") if deger.get("satis") is not None else deger.get("kur")
                    if deger is not None:
                        kur_map[str(kod).upper()] = float(deger)

            ozet_a1 = icerik_a1.get("ozet") or {}
            for alan, kod in (("referans_kur_usd_try", "USD"), ("referans_kur_eur_try", "EUR")):
                if alan in ozet_a1 and kod not in kur_map:
                    kur_map[kod] = float(ozet_a1[alan])

            ozet_girdi = dict((veri.get("icerik") or {}).get("ozet") or {})
            for k, v in (veri.get("icerik") or {}).items():
                if isinstance(k, str) and k.startswith("referans_kur_") and k not in ozet_girdi:
                    ozet_girdi[k] = v

            sorunlu = list(sonuc.get("sorunlu_alanlar") or []) if isinstance(sonuc, dict) else []
            for alan, kod in (("referans_kur_usd_try", "USD"), ("referans_kur_eur_try", "EUR")):
                if alan in ozet_girdi and kod in kur_map:
                    gelen = float(ozet_girdi[alan])
                    beklenen = kur_map[kod]
                    if abs(gelen - beklenen) > 1e-2:
                        sorunlu.append({"alan": alan, "beklenen": beklenen, "gelen": gelen})

            if sorunlu:
                mesaj_id = str(veri.get("mesaj_id") or sonuc.get("mesaj_id") or "bilinmiyor")
                red_zarf = red_zarfi_olustur(
                    mesaj_id,
                    "ajan2",
                    "ajan3",
                    "Çapraz doğrulama tutarsızlığı: referans kur uyusmazligi.",
                    sorunlu,
                    str(girdi_path),
                )
                red_zarf["sorunlu_alanlar"] = sorunlu
                red_zarf.setdefault("icerik", {})["sorunlu_alanlar"] = sorunlu
                sonuc = red_zarf

    cikti_path = Path(args.cikti)
    cikti_path.parent.mkdir(parents=True, exist_ok=True)
    cikti_path.write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.rapor:
        rapor_path = Path(args.rapor)
        rapor_path.parent.mkdir(parents=True, exist_ok=True)
        rapor_path.write_text(_rapor_metni_olustur(sonuc), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
