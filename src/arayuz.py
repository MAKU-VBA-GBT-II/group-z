#!/usr/bin/env python3
"""Grup Z Arayüz: etkileşimli terminal bileşenleri (İnşa Haftası 2).

Dört bileşen burada yoğunlaşır:
(a) iş girişi ve araç seçimi, (b) canlı ilerleme satırı, (c) izin onay ekranı
(izin kararı src/cekirdek.py içinde verilir), (d) sonuç ekranı.
"""

from __future__ import annotations

import html
import json
import math
import os
import re
import signal
import subprocess
import tempfile
import threading
import uuid
import webbrowser
from email.parser import BytesParser
from email.policy import default as email_policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit


def is_girisi(ayar: dict[str, Any]) -> str:
    """(a) Kullanıcıdan iş metnini alır; boş bırakılırsa varsayılan görevi kullanır."""
    print("=" * 60)
    print("GRUP Z — Çok Ajanlı Tedarik Zinciri (Ajan 1 -> Ajan 2 -> Ajan 3)")
    print("=" * 60)
    varsayilan = ayar.get("varsayilan_gorev", "")
    if varsayilan:
        print(f"Varsayılan iş: {varsayilan}")
    metin = input("İş metni (boş geçerseniz varsayılan iş kullanılır): ").strip()
    return metin or varsayilan


def arac_secimi(ayar: dict[str, Any]) -> str:
    """(a) Ayardaki araç listesinden Zed ACP aracı seçtirir."""
    liste = ayar.get("arac_listesi") or list(ayar.get("ajanlar", {}).keys())
    varsayilan = ayar.get("varsayilan_arac", liste[0] if liste else "")
    print("\nKullanılabilir Zed ACP araçları:")
    for i, ad in enumerate(liste, 1):
        aciklama = ayar.get("ajanlar", {}).get(ad, {}).get("ad", "")
        isaret = " (varsayılan)" if ad == varsayilan else ""
        print(f"  {i}. {ad} — {aciklama}{isaret}")
    secim = input(f"Araç seç [1-{len(liste)}], boş = {varsayilan}: ").strip()
    if not secim:
        return varsayilan
    if secim.isdigit() and 1 <= int(secim) <= len(liste):
        return liste[int(secim) - 1]
    if secim in liste:
        return secim
    print(f"  Geçersiz seçim, varsayılan kullanılıyor: {varsayilan}")
    return varsayilan


def ilerleme_yaz(ajan_adi: str, sira: int, toplam: int, deneme: int, geri: int, max_geri: int) -> None:
    """(b) Canlı ilerleme: hangi ajan, kaçıncı tur, geri gönderme sayacı."""
    print(
        f"\n[Ajan {sira}/{toplam} | {ajan_adi} | tur {deneme} | "
        f"geri gönderme {geri}/{max_geri}]",
        flush=True,
    )


def red_bilgisi_yaz(veri: dict[str, Any]) -> None:
    """Geri gönderme zarfını ekranda özetler."""
    print("  -- GERİ GÖNDERME (RED) --")
    print(f"  hedef_ajan     : {veri.get('hedef_ajan')}")
    print(f"  gerekce        : {veri.get('gerekce')}")
    sorunlu = veri.get("sorunlu_alanlar") or []
    for s in sorunlu[:5]:
        print(f"  sorunlu alan   : {s.get('alan')} | beklenen: {s.get('beklenen')} | gelen: {s.get('gelen')}")


def sonuc_goster(cikti_yolu: Path, veri: dict[str, Any]) -> None:
    """(d) Son çıktıyı ekranda gösterir."""
    print("\n" + "=" * 60)
    print("SONUÇ")
    print("=" * 60)
    print(f"Çıktı dosyası : {cikti_yolu}")
    print(f"mesaj_id      : {veri.get('mesaj_id')}")
    print(f"gonderen      : {veri.get('gonderen')}")
    print(f"durum         : {veri.get('durum')}")
    ozet = (veri.get("icerik") or {}).get("ozet") if isinstance(veri.get("icerik"), dict) else None
    if isinstance(ozet, dict):
        print("Özet          :")
        for anahtar, deger in ozet.items():
            print(f"  {anahtar}: {deger}")
    else:
        metin = json.dumps(veri.get("icerik"), ensure_ascii=False)
        print(f"icerik        : {metin[:800]}")


WEB_HOST = "127.0.0.1"
DEFAULT_PRICE_THRESHOLD = 10.0
DEFAULT_COMMODITY_THRESHOLD = 15.0
MAX_FORM_BYTES = 10 * 1024 * 1024


def temiz_dosya_adi(ad: str) -> str:
    """Yüklenen dosya adından yalnızca güvenli, düz bir CSV adı üretir."""
    parca = re.split(r"[/\\]", ad or "")[-1]
    parca = re.sub(r"[^A-Za-z0-9_.-]", "_", parca).strip(" ._")
    if not parca:
        parca = "siparisler.csv"
    if not parca.lower().endswith(".csv"):
        parca += ".csv"
    return parca[:120]


def parse_multipart(content_type: str, body: bytes) -> tuple[dict[str, str], tuple[str, bytes] | None]:
    """Stdlib email parser ile multipart form alanlarını ve dosyayı okur."""
    if not content_type.lower().startswith("multipart/form-data"):
        raise ValueError("multipart form gerekli")
    baslik = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8")
    mesaj = BytesParser(policy=email_policy).parsebytes(baslik + body)
    if not mesaj.is_multipart():
        raise ValueError("geçersiz multipart form")
    alanlar: dict[str, str] = {}
    dosya: tuple[str, bytes] | None = None
    for part in mesaj.iter_parts():
        ad = part.get_param("name", header="content-disposition")
        if not ad:
            continue
        payload = part.get_payload(decode=True) or b""
        filename = part.get_filename()
        if filename is not None:
            dosya = (filename, payload)
        else:
            charset = part.get_content_charset() or "utf-8"
            alanlar[ad] = payload.decode(charset, errors="replace")
    return alanlar, dosya


WEB_INDEX = """<!doctype html>
<html lang="tr">
<head><meta charset="utf-8"><title>Grup Z Web GUI</title></head>
<body>
<h1>Grup Z Web GUI</h1>
<form method="post" action="/start" enctype="multipart/form-data">
<label>Sipariş CSV: <input type="file" name="csv" accept=".csv"></label>
<label>Sipariş fiyat eşiği (%): <input type="number" name="price_threshold" value="10" step="any" min="0"></label>
<label>Emtia hareket eşiği (%): <input type="number" name="commodity_threshold" value="15" step="any" min="0"></label>
<button type="submit">Başlat</button>
</form>
<form method="post" action="/cancel"><button type="submit">İptal</button></form>
<div id="status">__STATUS__</div>
<script>
function durumYaz(mesaj) {
    document.getElementById("status").textContent = mesaj;
}
</script>
</body>
</html>
"""


def render_index(durum: str = "") -> str:
    return WEB_INDEX.replace("__STATUS__", html.escape(durum, quote=True))


class WebGuiApplication:
    """Web formundan alt süreç başlatan ve sürecin ağaçlarını sonlandıran uygulamanın durumu."""

    def __init__(
        self,
        kok: Path,
        python_executable: str,
        command_factory: Callable[[Path | None, float, float], list[str]] | None = None,
    ) -> None:
        self.kok = kok
        self.python_executable = python_executable
        self.command_factory = command_factory or self._varsayilan_komut
        self._temp = tempfile.TemporaryDirectory(prefix="grup-z-web-")
        self.temp_path = Path(self._temp.name)
        self.process: subprocess.Popen | None = None
        self.last_csv_path: Path | None = None
        self._lock = threading.Lock()

    def _varsayilan_komut(self, csv_path: Path | None, fiyat: float, emtia: float) -> list[str]:
        gorev = (
            f"Sipariş CSV: {csv_path if csv_path else 'yok'}; "
            f"sipariş fiyat eşiği: {fiyat}%; emtia hareket eşiği: {emtia}%"
        )
        return [self.python_executable, str(self.kok / "src" / "cekirdek.py"), "--is", gorev]

    def _save_upload(self, dosya: tuple[str, bytes] | None) -> Path | None:
        if not dosya or not dosya[0]:
            return None
        filename, data = dosya
        ad = temiz_dosya_adi(filename)
        hedef = self.temp_path / ad
        if hedef.exists():
            hedef = self.temp_path / f"{Path(ad).stem}-{uuid.uuid4().hex[:8]}{Path(ad).suffix}"
        hedef.write_bytes(data)
        return hedef

    def start(
        self,
        dosya: tuple[str, bytes] | None,
        fiyat_esigi: float = DEFAULT_PRICE_THRESHOLD,
        emtia_esigi: float = DEFAULT_COMMODITY_THRESHOLD,
    ) -> dict[str, Any]:
        fiyat = float(fiyat_esigi)
        emtia = float(emtia_esigi)
        if not math.isfinite(fiyat) or not math.isfinite(emtia) or fiyat < 0 or emtia < 0:
            raise ValueError("geçersiz eşik")
        with self._lock:
            if self.process is not None and self.process.poll() is None:
                raise RuntimeError("Bir süreç zaten çalışıyor")
            self.process = None
            csv_path = self._save_upload(dosya)
            self.last_csv_path = csv_path
            komut = self.command_factory(csv_path, fiyat, emtia)
            secenekler: dict[str, Any] = {
                "cwd": str(self.kok),
                "stdin": subprocess.DEVNULL,
                "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL,
            }
            if os.name == "nt":
                secenekler["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            else:
                secenekler["start_new_session"] = True
            self.process = subprocess.Popen(komut, **secenekler)
            return {
                "status": "started",
                "pid": self.process.pid,
                "csv_name": csv_path.name if csv_path else None,
                "price_threshold": fiyat,
                "commodity_threshold": emtia,
            }

    @staticmethod
    def _taskkill(pid: int) -> None:
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            pass

    @staticmethod
    def _terminate_tree(process: subprocess.Popen) -> None:
        if os.name == "nt":
            WebGuiApplication._taskkill(process.pid)
        else:
            try:
                os.killpg(os.getpgid(process.pid), signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                try:
                    process.terminate()
                except ProcessLookupError:
                    pass
        try:
            process.wait(timeout=5)
            return
        except subprocess.TimeoutExpired:
            pass
        if os.name == "nt":
            WebGuiApplication._taskkill(process.pid)
        else:
            try:
                os.killpg(os.getpgid(process.pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    def cancel(self) -> bool:
        with self._lock:
            process = self.process
            self.process = None
            if process is None:
                return False
            if process.poll() is None:
                self._terminate_tree(process)
            return True

    def close(self) -> None:
        try:
            self.cancel()
        finally:
            self._temp.cleanup()


def _handler(app: WebGuiApplication) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, veri: dict[str, Any]) -> None:
            self._send(status, json.dumps(veri, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        @staticmethod
        def _sayi(alanlar: dict[str, str], ad: str, alternatif: str, varsayilan: float) -> float:
            ham = alanlar.get(ad, alanlar.get(alternatif, ""))
            if ham in (None, ""):
                return varsayilan
            try:
                deger = float(ham)
            except (TypeError, ValueError) as exc:
                raise ValueError("geçersiz eşik") from exc
            if not math.isfinite(deger) or deger < 0:
                raise ValueError("geçersiz eşik")
            return deger

        def do_GET(self) -> None:
            yol = urlsplit(self.path).path
            if yol in ("/", "/index.html"):
                self._send(200, render_index().encode("utf-8"), "text/html; charset=utf-8")
            elif yol == "/health":
                self._json(200, {"status": "ok"})
            else:
                self._json(404, {"error": "bulunamadı"})

        def do_POST(self) -> None:
            yol = urlsplit(self.path).path
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 0:
                    raise ValueError("geçersiz içerik uzunluğu")
                if length > MAX_FORM_BYTES:
                    self._json(413, {"error": "form çok büyük"})
                    return
                body = self.rfile.read(length) if length else b""
                if yol == "/start":
                    alanlar, dosya = parse_multipart(self.headers.get("Content-Type", ""), body)
                    fiyat = self._sayi(alanlar, "price_threshold", "fiyat_esigi", DEFAULT_PRICE_THRESHOLD)
                    emtia = self._sayi(alanlar, "commodity_threshold", "emtia_esigi", DEFAULT_COMMODITY_THRESHOLD)
                    self._json(200, app.start(dosya, fiyat, emtia))
                elif yol == "/cancel":
                    self._json(200, {"status": "cancelled" if app.cancel() else "no_process"})
                else:
                    self._json(404, {"error": "bulunamadı"})
            except (ValueError, RuntimeError):
                self._json(400, {"error": "geçersiz istek"})
            except Exception:
                self._json(500, {"error": "sunucu hatası"})

    return Handler


def create_server(app: WebGuiApplication, port: int = 0, host: str = WEB_HOST) -> ThreadingHTTPServer:
    if host != WEB_HOST:
        raise ValueError("Yalnızca 127.0.0.1 izinlidir")
    server = ThreadingHTTPServer((host, port), _handler(app))
    server.daemon_threads = True
    return server


def serve_web(kok: Path, python_executable: str, port: int = 8765, open_browser: bool = True) -> None:
    app = WebGuiApplication(kok, python_executable)
    server: ThreadingHTTPServer | None = None
    try:
        server = create_server(app, port)
        url = f"http://{WEB_HOST}:{server.server_address[1]}/"
        print(f"[WEB] {url}", flush=True)
        if open_browser:
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    finally:
        if server is not None:
            server.server_close()
        app.close()
