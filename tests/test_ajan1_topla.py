"""Ajan 1 testleri — ağ ve tarayıcı olmadan (kaynaklar taklit edilir).

Çalıştırma (repo kök dizininden):
    python -m unittest tests/test_ajan1_topla.py -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import ajan1_topla as a1  # noqa: E402

KUR = [{"para_birimi": "USD", "alis": 40.0, "satis": 40.1},
       {"para_birimi": "EUR", "alis": 44.0, "satis": 44.2}]
EMTIA = [{"emtia_adi": "Bakır", "birim_fiyat_usd": 4.5}]
LIMAN = [{"liman_adi": "Mersin Uluslararası Limanı", "durum": "Normal", "risk_katsayisi": 1.0}]


def kaynaklari_tak(kur=lambda: KUR, emtia=lambda: EMTIA, liman=lambda: LIMAN):
    return mock.patch.multiple(a1, tcmb_kurlari_cek=kur,
                               trading_economics_emtia_cek=emtia,
                               denizcilik_duyurulari_cek=liman)


def hata_ver(exc):
    def f():
        raise exc
    return f


class ZarfTesti(unittest.TestCase):
    def test_zarf_sozlesmeye_uyar(self):
        with kaynaklari_tak(), tempfile.TemporaryDirectory() as d:
            m = a1.topla_ve_kaydet(Path(d) / "ajan1.json", bekleme_sn=0)
        self.assertEqual(a1.mesaj_dogrula(m), [])
        self.assertEqual(m["asama"], "alma")
        self.assertEqual(m["durum"], "kabul")
        self.assertEqual(m["gonderen"], "ajan1")
        self.assertIn("zaman", m)
        self.assertNotIn("uretim_zamani", m)
        self.assertEqual(set(m), set(a1.ZARF_ALANLARI))

    def test_zaman_iso8601(self):
        from datetime import datetime
        with kaynaklari_tak(), tempfile.TemporaryDirectory() as d:
            m = a1.topla_ve_kaydet(Path(d) / "x.json", bekleme_sn=0)
        datetime.fromisoformat(m["zaman"])

    def test_dosya_yazilir(self):
        with kaynaklari_tak(), tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "runs" / "o1" / "ajan1.json"
            a1.topla_ve_kaydet(yol, bekleme_sn=0)
            self.assertTrue(yol.exists())
            self.assertEqual(json.loads(yol.read_text("utf-8"))["asama"], "alma")


class HataTesti(unittest.TestCase):
    def test_bos_sonuc_anlamli_hata(self):
        with self.assertRaises(a1.KaynakHatasi) as c:
            a1.kaynak_calistir("TCMB", lambda: [], 0)
        self.assertIn("boş sonuç", c.exception.neden)

    def test_zaman_asimi_tekrar_dener_sonra_hata(self):
        sayac = {"n": 0}

        def f():
            sayac["n"] += 1
            raise a1.requests.Timeout("x")
        with self.assertRaises(a1.KaynakHatasi) as c:
            a1.kaynak_calistir("TCMB", f, 0)
        self.assertEqual(sayac["n"], a1.DENEME_SAYISI)
        self.assertIn("zaman aşımı", c.exception.neden)

    def test_siki_modda_kaynak_hatasi_dosya_yazmaz(self):
        with kaynaklari_tak(liman=hata_ver(RuntimeError("sayfa boş"))), \
                tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "ajan1.json"
            with self.assertRaises(RuntimeError) as c:
                a1.topla_ve_kaydet(yol, bekleme_sn=0)
            self.assertIn("Denizcilik", str(c.exception))
            self.assertFalse(yol.exists())

    def test_kismi_modda_eksik_kaynak_isaretlenir(self):
        with kaynaklari_tak(emtia=hata_ver(RuntimeError("tablo yok"))), \
                tempfile.TemporaryDirectory() as d:
            m = a1.topla_ve_kaydet(Path(d) / "a.json", kismi=True, bekleme_sn=0)
        self.assertNotIn("emtialar", m["icerik"])
        self.assertIn("eksik_kaynaklar", m["icerik"])
        self.assertEqual(a1.mesaj_dogrula(m), [])

    def test_hepsi_basarisizsa_kismi_modda_da_hata(self):
        h = hata_ver(RuntimeError("yok"))
        with kaynaklari_tak(kur=h, emtia=h, liman=h), tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):
                a1.topla_ve_kaydet(Path(d) / "a.json", kismi=True, bekleme_sn=0)


class RedTesti(unittest.TestCase):
    def _zarf(self, d, **ek):
        z = {"durum": "red", "hedef_ajan": "ajan1", "gerekce": "kur alanı eksik",
             "sorunlu_alanlar": ["kurlar.alis"]}
        z.update(ek)
        yol = Path(d) / "red.json"
        yol.write_text(json.dumps(z), encoding="utf-8")
        return yol

    def test_gecerli_red_okunur(self):
        with tempfile.TemporaryDirectory() as d:
            z = a1.red_oku(self._zarf(d))
        self.assertEqual(z["hedef_ajan"], "ajan1")

    def test_gerekcesiz_red_gecersiz(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                a1.red_oku(self._zarf(d, gerekce=" "))

    def test_baska_ajana_yonelik_red_gecersiz(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                a1.red_oku(self._zarf(d, hedef_ajan="ajan2"))

    def test_etkilenen_kaynaklar(self):
        self.assertEqual(a1.etkilenen_kaynaklar(["kurlar.alis"]), ["kurlar"])
        self.assertEqual(a1.etkilenen_kaynaklar(["liman_duyurulari[0].risk_katsayisi"]),
                         ["liman_duyurulari"])
        self.assertEqual(a1.etkilenen_kaynaklar(["bilinmeyen_alan"]), list(a1.KAYNAKLAR))

    def test_yeniden_toplama_yalniz_ilgili_kaynagi_ceker(self):
        cagrilar = []

        def kur():
            cagrilar.append("kur")
            return KUR

        def liman():
            cagrilar.append("liman")
            return LIMAN
        onceki = {"kurlar": KUR, "emtialar": EMTIA, "liman_duyurulari": LIMAN}
        with kaynaklari_tak(kur=kur, liman=liman), tempfile.TemporaryDirectory() as d:
            m = a1.topla_ve_kaydet(Path(d) / "a.json", anahtarlar=["liman_duyurulari"],
                                   onceki=onceki, bekleme_sn=0)
        self.assertEqual(cagrilar, ["liman"])
        self.assertEqual(set(m["icerik"]) - {"kaynaklar"},
                         {"kurlar", "emtialar", "liman_duyurulari"})


class TemizlikTesti(unittest.TestCase):
    def test_yol_token_bearer_silinir(self):
        s = a1.temizle(r"Hata C:\Users\ceren\Desktop\x.py Bearer abc.def token=XYZ123")
        self.assertNotIn("ceren", s)
        self.assertNotIn("abc.def", s)
        self.assertNotIn("XYZ123", s)


class CikisYoluTesti(unittest.TestCase):
    def test_varsayilan_yol_runs_oturum(self):
        with kaynaklari_tak(), tempfile.TemporaryDirectory() as d:
            kok = Path(d)
            with mock.patch.object(a1, "__file__", str(kok / "src" / "ajan1_topla.py")):
                (kok / "src").mkdir()
                kod = a1.main(["--oturum-id", "oturum-test"])
            self.assertEqual(kod, 0)
            self.assertTrue((kok / "runs" / "oturum-test" / "ajan1.json").exists())

class RobotsTesti(unittest.TestCase):
    URL = "https://ornek.com/sayfa"

    def test_ag_hatasinda_false_doner(self):
        with mock.patch.object(a1.requests, "get",
                               side_effect=a1.requests.ConnectionError("ağ yok")):
            self.assertFalse(a1.robots_izinli_mi(self.URL))

    def test_http_200_disinda_false_doner(self):
        for kod in (403, 404, 500):
            with self.subTest(kod=kod):
                yanit = mock.Mock(status_code=kod, text="")
                with mock.patch.object(a1.requests, "get", return_value=yanit):
                    self.assertFalse(a1.robots_izinli_mi(self.URL))

    def test_izin_veren_robots_true_doner(self):
        yanit = mock.Mock(status_code=200, text="User-agent: *\nAllow: /")
        with mock.patch.object(a1.requests, "get", return_value=yanit):
            self.assertTrue(a1.robots_izinli_mi(self.URL))


if __name__ == "__main__":
    unittest.main()
