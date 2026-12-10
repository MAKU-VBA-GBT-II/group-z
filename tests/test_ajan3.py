"""Ajan 3 (src/ajan3_denetim.py) birim testleri.

Çalıştırma (repo kökünden):
    python tests/test_ajan3.py
"""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
if str(KOK) not in sys.path:
    sys.path.insert(0, str(KOK))

from src import ajan3_denetim  # noqa: E402


def ornek_gecerli_plan() -> dict:
    return {
        "mesaj_id": "msg-a2-test-001",
        "gonderen": "ajan2",
        "alici": "ajan3",
        "asama": "teslim",
        "durum": "onay",
        "icerik": {
            "ozet": {
                "toplam_siparis_sayisi": 1,
                "toplam_baz_maliyet_tl": 1000.0,
                "toplam_uyarlanmis_maliyet_tl": 1050.0,
                "doviz_maruziyet_orani": 1.0,
                "referans_kur_usd_try": 35.42,
                "referans_kur_eur_try": 38.65,
                "maks_kur_degisim_yuzde": 10.0,
                "maks_emtia_sapma_yuzde": 15.0,
                "kaynak": "data/tedarik_siparisleri.csv + data/ajan1_gercek_cikti.json",
                "uretim_zamani": "2026-12-03T11:00:00+03:00",
            },
            "tedarik_plani": [
                {
                    "siparis_id": "SIP-0001",
                    "tedarikci": "Marmara Endüstri",
                    "onerilen_tedarikci": "Marmara Endüstri",
                    "ilgili_emtia": "Alüminyum",
                    "teslimat_limani": "Ambarlı Limanı (İstanbul)",
                    "para_birimi": "USD",
                    "miktar": 10,
                    "birim_fiyat_tl": 100.0,
                    "piyasa_uyarlanmis_birim_fiyat_tl": 105.0,
                    "toplam_tutar_tl": 1050.0,
                    "kur_degisim_yuzde": 10.0,
                    "emtia_fiyat_sapma_yuzde": -15.0,
                    "liman_risk_katsayisi": 1.49,
                    "liman_aksama_riski": False,
                    "kaynak": "data/tedarik_siparisleri.csv + https://www.tcmb.gov.tr/kurlar/today.xml",
                    "uretim_zamani": "2026-12-03T11:00:00+03:00",
                }
            ],
        },
    }


class Ajan3DenetimTestleri(unittest.TestCase):
    def test_alma_gecerli_ve_kabul_durumu(self) -> None:
        veri = ornek_gecerli_plan()
        gecerli, red = ajan3_denetim.plan_girdisini_dogrula(veri, "data/test.json")
        self.assertTrue(gecerli)
        self.assertIsNone(red)

        veri_kabul = copy.deepcopy(veri)
        veri_kabul["durum"] = "kabul"
        gecerli_k, red_k = ajan3_denetim.plan_girdisini_dogrula(veri_kabul, "data/test.json")
        self.assertTrue(gecerli_k)
        self.assertIsNone(red_k)

    def test_alma_eksik_izlenebilirlik_red(self) -> None:
        veri = ornek_gecerli_plan()
        veri["durum"] = "red"
        veri["icerik"]["tedarik_plani"][0]["kaynak"] = ""
        del veri["icerik"]["ozet"]["uretim_zamani"]

        gecerli, red = ajan3_denetim.plan_girdisini_dogrula(veri, "data/bozuk.json")
        self.assertFalse(gecerli)
        assert red is not None
        self.assertEqual(red["durum"], "red")
        self.assertEqual(red["hedef_ajan"], "ajan2")
        self.assertEqual(red["alici"], "ajan2")
        self.assertEqual(red["gonderen"], "ajan3")
        alanlar = {s["alan"] for s in red["sorunlu_alanlar"]}
        self.assertIn("durum", alanlar)
        self.assertIn("icerik.ozet", alanlar)
        self.assertIn("icerik.tedarik_plani[0].kaynak", alanlar)

    def test_isleme_sinir_degerler_onay(self) -> None:
        veri = ornek_gecerli_plan()
        sonuc = ajan3_denetim.denetim_calistir(veri, "data/sinir.json")
        self.assertEqual(sonuc["durum"], "onay")
        self.assertEqual(sonuc["alici"], "cekirdek")
        self.assertEqual(sonuc["sonuc"]["ihlal_sayisi"], 0)
        self.assertIn("Alüminyum", sonuc["sonuc"]["emtia_ozeti"])

    def test_isleme_risk_ihlalleri_red(self) -> None:
        veri = ornek_gecerli_plan()
        satir = veri["icerik"]["tedarik_plani"][0]
        satir["kur_degisim_yuzde"] = 10.5
        satir["emtia_fiyat_sapma_yuzde"] = -15.5
        satir["liman_risk_katsayisi"] = 1.5

        sonuc = ajan3_denetim.denetim_calistir(veri, "data/ihlal.json")
        self.assertEqual(sonuc["durum"], "red")
        self.assertEqual(sonuc["hedef_ajan"], "ajan2")
        self.assertEqual(sonuc["alici"], "ajan2")
        ihlal_alanlari = {s["alan"] for s in sonuc["sorunlu_alanlar"]}
        self.assertEqual(
            ihlal_alanlari,
            {"kur_degisim_yuzde", "emtia_fiyat_sapma_yuzde", "liman_aksama_riski"},
        )

    def test_teslim_onay_ve_red_dosya_uretimi(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # Onay senaryosu: hem JSON hem Markdown raporu üretilmeli
            onay_girdi = tmp_dir / "onay_girdi.json"
            onay_cikti = tmp_dir / "onay_cikti.json"
            onay_rapor = tmp_dir / "onay_rapor.md"
            onay_girdi.write_text(json.dumps(ornek_gecerli_plan()), encoding="utf-8")

            sonuc_onay = ajan3_denetim.calistir(onay_girdi, onay_cikti, onay_rapor)
            self.assertEqual(sonuc_onay["durum"], "onay")
            self.assertEqual(sonuc_onay["alici"], "cekirdek")
            self.assertTrue(onay_cikti.exists())
            self.assertTrue(onay_rapor.exists())
            rapor_metni = onay_rapor.read_text(encoding="utf-8")
            self.assertIn("| Kaynak | Zaman |", rapor_metni)
            self.assertIn(sonuc_onay["zaman"], rapor_metni)

            # Red senaryosu: yalnızca red JSON üretilmeli, rapor üretilmemeli
            red_veri = ornek_gecerli_plan()
            red_veri["icerik"]["tedarik_plani"][0]["liman_aksama_riski"] = True
            red_girdi = tmp_dir / "red_girdi.json"
            red_cikti = tmp_dir / "red_cikti.json"
            red_rapor = tmp_dir / "red_rapor.md"
            red_girdi.write_text(json.dumps(red_veri), encoding="utf-8")

            sonuc_red = ajan3_denetim.calistir(red_girdi, red_cikti, red_rapor)
            self.assertEqual(sonuc_red["durum"], "red")
            self.assertEqual(sonuc_red["alici"], "ajan2")
            self.assertTrue(red_cikti.exists())
            self.assertFalse(red_rapor.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
