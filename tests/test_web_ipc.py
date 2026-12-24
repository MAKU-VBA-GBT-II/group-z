from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "src"))

import arayuz  # noqa: E402
import cekirdek  # noqa: E402

SAHTE_AJAN = str(KOK / "tests" / "sahte_acp_ajani.py")


def ayar_uret(tempdir: Path) -> dict:
    return {
        "zaman_asimi_sn": 60,
        "onay_modu": "otomatik",
        "max_geri_gonderme": 2,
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
        "senaryo": "HEP_KABUL",
    }


class WebIpcTest(unittest.TestCase):
    def test_decision_validation_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            channel = arayuz.WebIpcChannel(directory)
            request_id = "req-1"
            key = channel.key_for(request_id)
            decision_path = directory / f"decision-{key}.json"

            arayuz.write_ipc_decision(directory, key, "onayla")
            self.assertEqual(channel.wait_decision(request_id, timeout=0.01), "onayla")
            arayuz.write_ipc_decision(directory, key, "reddet")
            self.assertEqual(channel.wait_decision(request_id, timeout=0.01), "reddet")

            for content in ('{"decision":"onay"}', "{bad", "{}", ""):
                decision_path.write_text(content, encoding="utf-8")
                self.assertEqual(channel.wait_decision(request_id, timeout=0.01), "reddet")

            self.assertEqual(channel.wait_decision("timeout", timeout=0.01), "reddet")
            channel.shutdown()
            self.assertEqual(channel.wait_decision(request_id, timeout=1), "reddet")

    def test_unique_key_per_request_and_single_use_decision(self):
        # Eski karar tekrar kullanılamaz: her istek benzersiz anahtar alır,
        # karar okununca dosya silinir, aynı anahtarla ikinci okuma reddedilir.
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            channel = arayuz.WebIpcChannel(directory)
            key1 = channel.permission_request("req-1", agent="ajan1")
            key2 = channel.permission_request("req-1", agent="ajan2")
            self.assertNotEqual(key1, key2)

            arayuz.write_ipc_decision(directory, key1, "onayla", request_id="req-1")
            self.assertEqual(
                channel.wait_decision("req-1", timeout=0.01, request_key=key1), "onayla"
            )
            self.assertFalse((directory / f"decision-{key1}.json").exists())
            # Aynı karar dosyası tekrar okunamaz -> timeout -> reddet
            self.assertEqual(
                channel.wait_decision("req-1", timeout=0.01, request_key=key1), "reddet"
            )
            # Aynı request_id'li ikinci istek eski onayı kullanamaz
            self.assertEqual(
                channel.wait_decision("req-1", timeout=0.01, request_key=key2), "reddet"
            )

    def test_wrong_request_id_rejected(self):
        # Karar dosyasındaki request_id isteğinkiyle eşleşmiyorsa reddet.
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            channel = arayuz.WebIpcChannel(directory)
            key = channel.permission_request("req-1", agent="ajan1")
            arayuz.write_ipc_decision(directory, key, "onayla", request_id="req-999")
            self.assertEqual(
                channel.wait_decision("req-1", timeout=0.01, request_key=key), "reddet"
            )
            self.assertFalse((directory / f"decision-{key}.json").exists())

    def test_corrupt_file_and_timeout_rejected(self):
        # Bozuk/eksik karar dosyası ve zaman aşımı fail-closed: reddet.
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            channel = arayuz.WebIpcChannel(directory)
            key = channel.permission_request("req-1", agent="ajan1")
            decision_path = directory / f"decision-{key}.json"
            for content in ("{bad", "", "[]", '{"decision":"onay"}', "{}"):
                decision_path.write_text(content, encoding="utf-8")
                self.assertEqual(
                    channel.wait_decision("req-1", timeout=0.01, request_key=key), "reddet"
                )
                self.assertFalse(decision_path.exists())
            # Karar dosyası yok, süre doldu -> reddet
            self.assertEqual(
                channel.wait_decision("req-1", timeout=0.01, request_key=key), "reddet"
            )

    def test_core_permission_approve_and_reject(self):
        for decision, expected in (("onayla", True), ("reddet", False), ("onay", False)):
            with self.subTest(decision=decision), tempfile.TemporaryDirectory() as td:
                channel = mock.Mock()
                channel.key_for.return_value = "0123456789abcdef"
                channel.permission_request.return_value = "0123456789abcdef"
                channel.wait_decision.return_value = decision
                acp = cekirdek.AcpCekirdek(
                    Path(td), "sahte", [], "ajan", onay_modu="sor", web_channel=channel
                )
                acp._gonder = mock.Mock()
                params = {
                    "toolCall": {"title": "test", "kind": "test", "rawInput": {}},
                    "options": [
                        {"kind": "allow_once", "optionId": "allow"},
                        {"kind": "reject_once", "optionId": "reject"},
                    ],
                }
                with mock.patch("builtins.print"):
                    acp._izin_istegi_isle(1, params)
                self.assertEqual(acp.kayit["izinler"][0]["onaylandi"], expected)
                result = acp._gonder.call_args.args[0]["result"]["outcome"]
                self.assertEqual(result["optionId"], "allow" if expected else "reject")

    def test_real_status_events_from_chain(self):
        with tempfile.TemporaryDirectory() as td:
            tempdir = Path(td)
            channel = arayuz.WebIpcChannel(tempdir / "ipc")
            orchestrator = cekirdek.ZincirOrkestrator(
                KOK,
                ayar_uret(tempdir),
                "gerçek durum testi",
                "sahte",
                "otomatik",
                web_channel=channel,
            )
            result = orchestrator.calistir()
            self.assertEqual(result["durum"], "tamamlandi")
            events = [
                json.loads(file.read_text(encoding="utf-8"))
                for file in sorted((tempdir / "ipc").glob("event-*.json"))
            ]
            for agent in ("ajan1", "ajan2", "ajan3"):
                statuses = [
                    event["status"]
                    for event in events
                    if event.get("type") == "status" and event.get("agent") == agent
                ]
                self.assertEqual(statuses, ["Bekliyor", "Çalışıyor", "Tamamlandı"])

    def test_web_app_snapshot_and_decision(self):
        with tempfile.TemporaryDirectory() as td:
            app = arayuz.WebGuiApplication(
                KOK,
                sys.executable,
                command_factory=lambda csv_path, price, commodity: [sys.executable, "-c", "import time; time.sleep(60)"],
            )
            app.ipc_path = Path(td) / "ipc"
            app.ipc_path.mkdir()
            channel = arayuz.WebIpcChannel(app.ipc_path)
            channel.emit("status", agent="ajan1", status="Çalışıyor")
            key = channel.permission_request(99, agent="ajan1", title="Dosya izni", details="detay")

            snapshot = app.snapshot()
            self.assertEqual(snapshot["status"]["ajan1"], "Çalışıyor")
            self.assertEqual(snapshot["permissions"][0]["request_key"], key)
            self.assertTrue(app.decide(key, "onayla"))
            self.assertTrue((app.ipc_path / f"decision-{key}.json").exists())
            channel.emit("permission_result", request_key=key, decision="onayla")
            self.assertEqual(app.snapshot()["permissions"], [])
            app.close()


if __name__ == "__main__":
    unittest.main()
