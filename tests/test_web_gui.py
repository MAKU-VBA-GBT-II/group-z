from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "src"))

import arayuz  # noqa: E402
import baslat  # noqa: E402


def dummy_command(csv_path, price, commodity):
    return [sys.executable, "-c", "import time; time.sleep(60)"]


class WebGuiTest(unittest.TestCase):
    def setUp(self):
        self.app = arayuz.WebGuiApplication(KOK, sys.executable, command_factory=dummy_command)
        self.server = arayuz.create_server(self.app, 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.app.close()
        self.thread.join(timeout=5)

    def test_localhost_form_and_defaults(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        with self.opener.open(self.base_url + "/", timeout=10) as response:
            self.assertEqual(response.status, 200)
            body = response.read().decode("utf-8")
        for expected in (
            'name="csv"',
            'name="price_threshold"',
            'value="10"',
            'name="commodity_threshold"',
            'value="15"',
            "Başlat",
            "İptal",
            "textContent",
        ):
            self.assertIn(expected, body)

    def test_start_upload_defaults_and_cancel(self):
        boundary = "----GrupZTestBoundary"
        csv_data = b"siparis_id,birim_fiyat_tl\n1,100\n"
        body = b"".join(
            [
                (
                    f"--{boundary}\r\n"
                    'Content-Disposition: form-data; name="csv"; filename="../siparisler.csv"\r\n'
                    "Content-Type: text/csv\r\n\r\n"
                ).encode("utf-8"),
                csv_data,
                b"\r\n",
                f"--{boundary}--\r\n".encode("utf-8"),
            ]
        )
        request = urllib.request.Request(
            self.base_url + "/start",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        with self.opener.open(request, timeout=10) as response:
            self.assertEqual(response.status, 200)
            result = json.loads(response.read().decode("utf-8"))
        self.assertEqual(result["price_threshold"], 10.0)
        self.assertEqual(result["commodity_threshold"], 15.0)
        self.assertIsNotNone(self.app.last_csv_path)
        self.assertEqual(self.app.last_csv_path.parent, self.app.temp_path)
        self.assertEqual(self.app.last_csv_path.name, "siparisler.csv")
        self.assertEqual(self.app.last_csv_path.read_bytes(), csv_data)
        process = self.app.process
        self.assertIsNotNone(process)

        cancel_request = urllib.request.Request(self.base_url + "/cancel", data=b"", method="POST")
        with self.opener.open(cancel_request, timeout=10) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read().decode("utf-8"))["status"], "cancelled")
        self.assertIsNotNone(process.poll())
        self.assertIsNone(self.app.process)

    def test_filename_sanitizer(self):
        self.assertEqual(arayuz.temiz_dosya_adi("../..\\siparisler.csv"), "siparisler.csv")
        self.assertEqual(arayuz.temiz_dosya_adi(".."), "siparisler.csv")


class BaslatTest(unittest.TestCase):
    def test_sadece_kur(self):
        with (
            mock.patch.object(baslat, "ortam_kur") as kur,
            mock.patch.object(baslat, "dogrula") as dogrula,
            mock.patch.object(sys, "argv", ["baslat.py", "--sadece-kur"]),
        ):
            baslat.main()
        kur.assert_called_once_with()
        dogrula.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
