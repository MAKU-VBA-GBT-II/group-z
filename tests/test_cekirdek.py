#!/usr/bin/env python3
"""Çekirdek zincir birim testleri — SAHTE ACP ajanıyla (tests/sahte_acp_ajani.py).

Kapsam:
- Üç ajanlık zincir uçtan uca kabul ile tamamlanır.
- Red döngüsü: Ajan 2 bir kez red eder, Ajan 1 gerekçeyle yeniden çalışır, zincir tamamlanır.
- Üst sınır: sürekli red durumunda en fazla max_geri_gonderme turundan sonra çökmeden durur.
- Sözleşme ihlali: uyumsuz çıktıda hangi ajanın hangi alanı ihlal ettiği raporlanır.
- Maskeleme: kayıt metninde kullanıcı yolu/e-posta/token maskelenir.

Çalıştırma: python tests/test_cekirdek.py
Sahte kayıtlar yalnızca geçici dizin altına yazılır; runs/ ve logs/ temiz kalır.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "src"))

import cekirdek  # noqa: E402

SAHTE_AJAN = str(KOK / "tests" / "sahte_acp_ajani.py")


def ayar_uret(tempdir: Path, senaryo: str, max_geri: int = 2) -> dict:
    return {
        "zaman_asimi_sn": 60,
        "onay_modu": "otomatik",
        "max_geri_gonderme": max_geri,
        "kosu_dizini": str(tempdir / "runs"),
        "oturum_kayit_dizini": str(tempdir / "logs"),
        "ajanlar": {
            "sahte": {"ad": "Sahte ACP Ajanı", "komut": sys.executable, "argumanlar": [SAHTE_AJAN]}
        },
        "ajan_zinciri": [
            {"ad": "ajan1", "skill": ["src/ajan1_topla.py"], "cikti": "ajan1.json"},
            {"ad": "ajan2", "skill": ["src/ajan2_analiz.py"], "cikti": "ajan2.json"},
            {"ad": "ajan3", "skill": ["skills/ajan3-teslim/SKILL.md"], "cikti": "ajan3.json"},
        ],
        "senaryo": senaryo,
    }


class ZincirTest(unittest.TestCase):
    def calistir(self, senaryo: str, max_geri: int = 2) -> tuple[dict, Path, Path]:
        tempdir = Path(tempfile.mkdtemp(prefix="sahte-cekirdek-"))
        ayar = ayar_uret(tempdir, senaryo, max_geri)
        zincir = cekirdek.ZincirOrkestrator(
            KOK, ayar, is_metni=f"sahte test koşusu\nSENARYO: {senaryo}", arac_key="sahte", onay_modu="otomatik"
        )
        return zincir.calistir(), zincir.jsonl_yolu, tempdir

    def test_1_uctan_uca_kabul(self):
        sonuc, jsonl_yolu, tempdir = self.calistir("HEP_KABUL")
        self.assertEqual(sonuc["durum"], "tamamlandi", sonuc.get("mesaj"))
        self.assertEqual(sonuc["cikti"].name, "ajan3.json")
        veri = json.loads(sonuc["cikti"].read_text(encoding="utf-8"))
        self.assertEqual(veri["durum"], "kabul")
        self.assertTrue(jsonl_yolu.exists())
        olaylar = [json.loads(s) for s in jsonl_yolu.read_text(encoding="utf-8").splitlines() if s.strip()]
        self.assertTrue(any(o["olay"] == "kosu_tamamlandi" for o in olaylar))
        self.assertEqual(sonuc.get("geri_gonderme"), 0)

    def test_2_red_dongusu_tek_tur(self):
        sonuc, jsonl_yolu, _ = self.calistir("AJAN2_1_RED")
        self.assertEqual(sonuc["durum"], "tamamlandi", sonuc.get("mesaj"))
        self.assertEqual(sonuc.get("geri_gonderme"), 1)
        olaylar = [json.loads(s) for s in jsonl_yolu.read_text(encoding="utf-8").splitlines() if s.strip()]
        geri_olay = [o for o in olaylar if o["olay"] == "ajan_cikti" and o.get("durum") == "red"]
        self.assertEqual(len(geri_olay), 1, "tam 1 red zarfı beklenir")
        self.assertEqual(geri_olay[0]["ajan"], "ajan2")
        # Ajan 1 gerekçeyle yeniden çalışmış olmalı: 2 tur
        ajan1_turleri = [o for o in olaylar if o["olay"] == "ajan_cikti" and o["ajan"] == "ajan1"]
        self.assertEqual(len(ajan1_turleri), 2, "ajan1 başlangıç + 1 geri gönderme turu beklenir")

    def test_3_ust_sinir_cokmeden_durus(self):
        sonuc, jsonl_yolu, _ = self.calistir("SINIR_ASIMI", max_geri=2)
        self.assertEqual(sonuc["durum"], "ust_sinir_asildi")
        self.assertIn("üst sınırına ulaşıldı", sonuc["mesaj"])
        self.assertIn("sahte red gerekçesi", sonuc["mesaj"])
        olaylar = [json.loads(s) for s in jsonl_yolu.read_text(encoding="utf-8").splitlines() if s.strip()]
        self.assertTrue(any(o["olay"] == "ust_sinir_durusu" for o in olaylar))
        # Red zarfı sayısı = max_geri + 1 (son red üst sınırda durdurur)
        redler = [o for o in olaylar if o["olay"] == "ajan_cikti" and o.get("durum") == "red"]
        self.assertEqual(len(redler), 3)

    def test_4_sozlesme_ihlali_acik_hata(self):
        sonuc, _, _ = self.calistir("ZARF_HATALI")
        self.assertEqual(sonuc["durum"], "sozlesme_hatasi")
        self.assertIn("'ajan2'", sonuc["mesaj"])
        self.assertIn("hedef_ajan", sonuc["mesaj"])
        self.assertIn("gerekce", sonuc["mesaj"])

    def test_5_maskeleme(self):
        ornek = (
            "C:\\Users\\iremd\\run.cmd; admin@ornek.com; Bearer abc123token; "
            "token: s3cret; userId: 12345; /c/Users/iremd/log.json"
        )
        maskeli = cekirdek.maskele(ornek)
        self.assertNotIn("iremd", maskeli)
        self.assertNotIn("admin@ornek.com", maskeli)
        self.assertNotIn("abc123token", maskeli)
        self.assertNotIn("s3cret", maskeli)
        self.assertNotIn("12345", maskeli)
        self.assertIn("***", maskeli)

    def test_6_dogrulayici_eksik_alan(self):
        with tempfile.TemporaryDirectory() as td:
            yol = Path(td) / "ajan1.json"
            yol.write_text(json.dumps({"mesaj_id": "x", "gonderen": "ajan1", "durum": "kabul", "icerik": {}}),
                           encoding="utf-8")
            hata = cekirdek.cikti_dogrula(yol, "ajan1")
            self.assertIsNotNone(hata)
            self.assertIn("alici", hata)
            self.assertIn("ajan1", hata)

    def test_7_maskeleme_macos_yolu(self):
        # İH3: macOS yolu maskelenmeli (Windows desenine tutarlı: kullanıcı adı segmenti)
        self.assertEqual(cekirdek.maskele("/Users/ayse"), "/Users/***")
        self.assertNotIn("ayse", cekirdek.maskele("/Users/ayse/proje"))
        self.assertIn("/Users/***/proje", cekirdek.maskele("/Users/ayse/proje"))
        # Windows/git-bash/home desenleri hâlâ çalışmalı (mevcut mantık korunuyor)
        self.assertNotIn("iremd", cekirdek.maskele("C:\\Users\\iremd\\x.json"))
        self.assertNotIn("iremd", cekirdek.maskele("/c/Users/iremd/log.json"))
        self.assertNotIn("osman", cekirdek.maskele("/home/osman/dosya"))

    def test_8_maskeleme_json_anahtar_degerleri(self):
        ornek = json.dumps({"userId": "12345", "organizationId": "org-9", "email": "ayse@ornek.com", "isim": "Ayse"},
                           ensure_ascii=False)
        maskeli = cekirdek.maskele(ornek)
        self.assertNotIn("12345", maskeli)
        self.assertNotIn("org-9", maskeli)
        self.assertNotIn("ayse@ornek.com", maskeli)
        self.assertIn('"userId": "***"', maskeli)
        self.assertIn('"organizationId": "***"', maskeli)
        self.assertIn('"email": "***"', maskeli)
        # Maskeleme kapsamı dışı alan değeri dokunulmadan kalmalı
        self.assertIn("Ayse", maskeli)


class TestGuvenlik(unittest.TestCase):
    def test_9_acp_env_api_anahtarlari_kaldirilir(self):
        anahtarlar = (
            "OPENAI_API_KEY",
            "ANTHROPIC_API_KEY",
            "MISTRAL_API_KEY",
            "GEMINI_API_KEY",
            "GOOGLE_API_KEY",
            "MISTRAL_TOKEN",
        )
        with tempfile.TemporaryDirectory() as td:
            acp = cekirdek.AcpCekirdek(Path(td), "sahte", [], "test")
            with (
                mock.patch.dict(cekirdek.os.environ, {k: "" for k in anahtarlar}, clear=True),
                mock.patch.object(acp, "_komut_coz", return_value=["sahte"]),
                mock.patch.object(cekirdek.subprocess, "Popen") as popen,
                mock.patch.object(cekirdek.threading, "Thread"),
            ):
                popen.return_value.pid = 1
                acp.baslat()
                env = popen.call_args.kwargs["env"]
                for anahtar in anahtarlar:
                    self.assertNotIn(anahtar, env)

    def test_10_bos_enter_red_doner(self):
        with tempfile.TemporaryDirectory() as td:
            acp = cekirdek.AcpCekirdek(Path(td), "sahte", [], "test", onay_modu="sor")
            params = {
                "toolCall": {"title": "test", "kind": "test", "rawInput": {}},
                "options": [
                    {"kind": "allow_once", "optionId": "allow"},
                    {"kind": "reject_once", "optionId": "reject"},
                ],
            }
            with (
                mock.patch("builtins.input", return_value=""),
                mock.patch.object(acp, "_gonder") as gonder,
                mock.patch("builtins.print"),
            ):
                acp._izin_istegi_isle(1, params)
            self.assertFalse(acp.kayit["izinler"][0]["onaylandi"])
            self.assertEqual(gonder.call_args.args[0]["result"]["outcome"]["optionId"], "reject")

    def test_11_terminal_create_izinsiz_baslamaz(self):
        with tempfile.TemporaryDirectory() as td:
            acp = cekirdek.AcpCekirdek(Path(td), "sahte", [], "test", onay_modu="sor")
            with (
                mock.patch("builtins.input", return_value=""),
                mock.patch.object(cekirdek.subprocess, "Popen") as popen,
                mock.patch.object(acp, "_gonder") as gonder,
            ):
                acp._istemci_araci_isle(1, "terminal/create", {"command": "echo"})
            popen.assert_not_called()
            self.assertIn("error", gonder.call_args.args[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
