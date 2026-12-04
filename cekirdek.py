#!/usr/bin/env python3
"""Grup Z Çekirdek: Zed ACP (JSON-RPC 2.0 over stdio) istemcisi.

Özellikler:
- config.json üzerinden seçilen ACP uyumlu ajanı alt süreç olarak başlatır.
- initialize -> session/new -> session/prompt akışını yönetir.
- session/request_permission izin isteklerini yakalar ve terminalden onay alır.
- session/update akışını canlı gösterir; araç/komut izlerini zaman damgasıyla logs/ altına kaydeder.
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def simdi_iso() -> str:
    """Yerel saat dilimiyle ISO 8601 zaman damgası döndürür."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def guvenli_yol_coz(kok: Path, hedef: str) -> Path:
    """Dosya erişimini depo kök dizini içinde sınırlar."""
    aday = Path(hedef)
    if not aday.is_absolute():
        aday = kok / aday
    cozulen = aday.resolve()
    kok_cozulen = kok.resolve()
    if cozulen != kok_cozulen and kok_cozulen not in cozulen.parents:
        raise PermissionError(f"Depo dışı dosya erişimi engellendi: {hedef}")
    return cozulen


class AcpCekirdek:
    """Zed ACP (JSON-RPC 2.0 stdio) orkestrasyon ve izin yöneticisi."""

    def __init__(
        self,
        kok_dizin: Path,
        komut: str,
        argumanlar: list[str],
        ajan_adi: str,
        onay_modu: str = "sor",
        zaman_asimi_sn: int = 180,
    ) -> None:
        self.kok_dizin = kok_dizin.resolve()
        self.komut = komut
        self.argumanlar = argumanlar
        self.ajan_adi = ajan_adi
        self.onay_modu = onay_modu
        self.zaman_asimi_sn = zaman_asimi_sn

        self._proc: subprocess.Popen[str] | None = None
        self._id_sayac = 0
        self._gelen_kuyruk: queue.Queue[dict[str, Any]] = queue.Queue()
        self._bekleyen_yanitlar: dict[int, queue.Queue[dict[str, Any]]] = {}
        self._terminaller: dict[str, dict[str, Any]] = {}
        self._kilit = threading.Lock()
        self._stderr_satirlari: list[str] = []

        self.oturum_id: str | None = None
        self.ajan_metni: list[str] = []
        self.kayit: dict[str, Any] = {
            "oturum_baslangic": simdi_iso(),
            "ajan": ajan_adi,
            "komut": [komut, *argumanlar],
            "onay_modu": onay_modu,
            "gorev": "",
            "olaylar": [],
            "izinler": [],
            "arac_cagrilari": [],
            "yanit_ozeti": "",
            "durum": "baslatildi",
        }

    def _olay_ekle(self, tur: str, detay: Any) -> None:
        self.kayit["olaylar"].append(
            {"zaman": simdi_iso(), "tur": tur, "detay": detay}
        )

    def _komut_coz(self) -> list[str]:
        cozulen = shutil.which(self.komut)
        if not cozulen:
            raise FileNotFoundError(
                f"ACP komutu bulunamadı: '{self.komut}'. "
                f"Lütfen aracı kurun veya config.json içindeki 'ajanlar' ayarını kontrol edin."
            )
        return [cozulen, *self.argumanlar]

    def baslat(self) -> None:
        """ACP ajan alt sürecini başlatır ve okuyucu thread'leri kurar."""
        tam_komut = self._komut_coz()
        env = os.environ.copy()
        env.setdefault("PYTHONIOENCODING", "utf-8")

        self._proc = subprocess.Popen(
            tam_komut,
            cwd=str(self.kok_dizin),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
        )
        self._olay_ekle("alt_surec_basladi", {"pid": self._proc.pid, "komut": tam_komut})

        threading.Thread(target=self._stdout_oku, daemon=True).start()
        threading.Thread(target=self._stderr_oku, daemon=True).start()

    def _stdout_oku(self) -> None:
        assert self._proc and self._proc.stdout
        for satir in self._proc.stdout:
            temiz = satir.strip()
            if not temiz:
                continue
            try:
                mesaj = json.loads(temiz)
            except json.JSONDecodeError:
                self._olay_ekle("stdout_duz_metin", temiz)
                continue

            if "id" in mesaj and "method" not in mesaj:
                msg_id = mesaj["id"]
                with self._kilit:
                    q = self._bekleyen_yanitlar.get(msg_id)
                if q is not None:
                    q.put(mesaj)
                    continue
            self._gelen_kuyruk.put(mesaj)
        self._gelen_kuyruk.put({"_eof": True})

    def _stderr_oku(self) -> None:
        assert self._proc and self._proc.stderr
        for satir in self._proc.stderr:
            temiz = satir.rstrip()
            if temiz:
                self._stderr_satirlari.append(temiz)
                self._olay_ekle("stderr", temiz)

    def _gonder(self, nesne: dict[str, Any]) -> None:
        assert self._proc and self._proc.stdin
        veri = json.dumps(nesne, ensure_ascii=False) + "\n"
        with self._kilit:
            self._proc.stdin.write(veri)
            self._proc.stdin.flush()

    def _istek_gonder_ve_bekle(self, method: str, params: dict[str, Any]) -> Any:
        with self._kilit:
            self._id_sayac += 1
            req_id = self._id_sayac
            q: queue.Queue[dict[str, Any]] = queue.Queue()
            self._bekleyen_yanitlar[req_id] = q

        self._olay_ekle("rpc_istek", {"id": req_id, "method": method})
        self._gonder({"jsonrpc": "2.0", "id": req_id, "method": method, "params": params})

        son_zaman = time.monotonic() + self.zaman_asimi_sn
        while time.monotonic() < son_zaman:
            self._gelen_mesajlari_isle(bekleme_sn=0.05)
            try:
                yanit = q.get_nowait()
                with self._kilit:
                    self._bekleyen_yanitlar.pop(req_id, None)
                if "error" in yanit:
                    raise RuntimeError(f"ACP hatası ({method}): {yanit['error']}")
                return yanit.get("result")
            except queue.Empty:
                if self._proc and self._proc.poll() is not None and self._gelen_kuyruk.empty():
                    break

        with self._kilit:
            self._bekleyen_yanitlar.pop(req_id, None)
        stderr_bilgi = "\n".join(self._stderr_satirlari[-10:])
        raise TimeoutError(
            f"ACP '{method}' yanıtı zaman aşımına uğradı ({self.zaman_asimi_sn}s). "
            f"Son stderr:\n{stderr_bilgi}"
        )

    def _gelen_mesajlari_isle(self, bekleme_sn: float = 0.05) -> None:
        while True:
            try:
                mesaj = self._gelen_kuyruk.get(timeout=bekleme_sn)
                bekleme_sn = 0.0
            except queue.Empty:
                break

            if mesaj.get("_eof"):
                break

            method = mesaj.get("method")
            params = mesaj.get("params", {})
            req_id = mesaj.get("id")

            if method == "session/update":
                self._session_update_isle(params)
            elif method == "session/request_permission" and req_id is not None:
                self._izin_istegi_isle(req_id, params)
            elif method and req_id is not None:
                self._istemci_araci_isle(req_id, method, params)
            else:
                self._olay_ekle("diger_mesaj", mesaj)

    def _session_update_isle(self, params: dict[str, Any]) -> None:
        guncelleme = params.get("update", params)
        tur = guncelleme.get("sessionUpdate", "bilinmiyor")

        if tur == "agent_message_chunk":
            icerik = guncelleme.get("content", {})
            metin = icerik.get("text", "") if isinstance(icerik, dict) else str(icerik)
            if metin:
                self.ajan_metni.append(metin)
                print(metin, end="", flush=True)
        elif tur in ("tool_call", "tool_call_update"):
            bilgi = {
                "zaman": simdi_iso(),
                "tur": tur,
                "toolCallId": guncelleme.get("toolCallId"),
                "baslik": guncelleme.get("title"),
                "kategori": guncelleme.get("kind"),
                "durum": guncelleme.get("status"),
                "girdi": guncelleme.get("rawInput"),
            }
            self.kayit["arac_cagrilari"].append(bilgi)
            print(
                f"\n[ARAÇ | {bilgi['zaman']}] {bilgi['baslik'] or bilgi['kategori'] or tur} "
                f"-> durum={bilgi['durum']}",
                flush=True,
            )
        else:
            self._olay_ekle(f"session_update:{tur}", guncelleme)

    def _izin_secenegi_sec(self, secenekler: list[dict[str, Any]], izin_ver: bool) -> dict[str, Any]:
        tercih_turleri = ("allow_once", "allow_always") if izin_ver else ("reject_once", "reject_always")
        for tur in tercih_turleri:
            for sec in secenekler:
                if sec.get("kind") == tur:
                    return {"outcome": "selected", "optionId": sec["optionId"]}
        if izin_ver and secenekler:
            return {"outcome": "selected", "optionId": secenekler[0]["optionId"]}
        return {"outcome": "cancelled"}

    def _izin_istegi_isle(self, req_id: Any, params: dict[str, Any]) -> None:
        arac = params.get("toolCall", {})
        secenekler = params.get("options", [])
        baslik = arac.get("title") or arac.get("kind") or "Bilinmeyen Araç"
        girdi = arac.get("rawInput", {})

        print(f"\n\n[İZİN İSTEĞİ | {simdi_iso()}]")
        print(f"  Araç  : {baslik}")
        if girdi:
            print(f"  Girdi : {json.dumps(girdi, ensure_ascii=False)}")

        if self.onay_modu == "otomatik":
            izin_ver = True
            print("  Karar : Otomatik onay verildi (--onay-modu otomatik)")
        else:
            cevap = input("  Bu aracın çalışmasına izin verilsin mi? [e/h]: ").strip().lower()
            izin_ver = cevap in ("e", "evet", "y", "yes", "")

        outcome = self._izin_secenegi_sec(secenekler, izin_ver)
        self.kayit["izinler"].append(
            {
                "zaman": simdi_iso(),
                "arac": baslik,
                "girdi": girdi,
                "onaylandi": izin_ver,
                "sonuc": outcome,
            }
        )
        self._gonder({"jsonrpc": "2.0", "id": req_id, "result": {"outcome": outcome}})

    def _istemci_araci_isle(self, req_id: Any, method: str, params: dict[str, Any]) -> None:
        """ACP istemci yetenekleri (fs/*, terminal/*) çağrıldığında güvenli biçimde yürütür."""
        try:
            if method == "fs/read_text_file":
                yol = guvenli_yol_coz(self.kok_dizin, params["path"])
                icerik = yol.read_text(encoding="utf-8")
                sonuc: dict[str, Any] = {"content": icerik}
            elif method == "fs/write_text_file":
                yol = guvenli_yol_coz(self.kok_dizin, params["path"])
                yol.parent.mkdir(parents=True, exist_ok=True)
                yol.write_text(params.get("content", ""), encoding="utf-8")
                sonuc = {}
            elif method == "terminal/create":
                tid = f"term-{uuid.uuid4().hex[:8]}"
                cmd = [params["command"], *params.get("args", [])]
                cwd = guvenli_yol_coz(self.kok_dizin, params.get("cwd") or ".")
                p = subprocess.Popen(
                    cmd,
                    cwd=str(cwd),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                self._terminaller[tid] = {"proc": p, "cikti": ""}
                self.kayit["arac_cagrilari"].append(
                    {"zaman": simdi_iso(), "tur": "terminal/create", "komut": cmd, "terminalId": tid}
                )
                sonuc = {"terminalId": tid}
            elif method == "terminal/output":
                tid = params["terminalId"]
                t = self._terminaller[tid]
                p = t["proc"]
                if p.poll() is not None and p.stdout:
                    t["cikti"] += p.stdout.read()
                sonuc = {
                    "output": t["cikti"],
                    "truncated": False,
                    "exitStatus": {"exitCode": p.returncode} if p.poll() is not None else None,
                }
            elif method == "terminal/wait_for_exit":
                tid = params["terminalId"]
                t = self._terminaller[tid]
                p = t["proc"]
                out, _ = p.communicate(timeout=60)
                t["cikti"] += out or ""
                sonuc = {"exitCode": p.returncode}
            elif method == "terminal/release":
                self._terminaller.pop(params["terminalId"], None)
                sonuc = {}
            elif method == "terminal/kill":
                t = self._terminaller.get(params["terminalId"])
                if t:
                    t["proc"].kill()
                sonuc = {}
            else:
                self._gonder(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {"code": -32601, "message": f"Desteklenmeyen yöntem: {method}"},
                    }
                )
                return

            self._olay_ekle("istemci_arac_sonucu", {"method": method, "basarili": True})
            self._gonder({"jsonrpc": "2.0", "id": req_id, "result": sonuc})
        except Exception as exc:
            self._olay_ekle("istemci_arac_hatasi", {"method": method, "hata": str(exc)})
            self._gonder(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32000, "message": str(exc)},
                }
            )

    def calistir(self, gorev: str) -> dict[str, Any]:
        """Tam ACP oturumunu yürütür: initialize -> session/new -> session/prompt."""
        self.kayit["gorev"] = gorev
        try:
            self.baslat()

            init_sonuc = self._istek_gonder_ve_bekle(
                "initialize",
                {
                    "protocolVersion": 1,
                    "clientInfo": {"name": "grup-z-cekirdek", "version": "0.1.0"},
                    "clientCapabilities": {
                        "fs": {"readTextFile": True, "writeTextFile": True},
                        "terminal": True,
                    },
                },
            )
            self._olay_ekle("initialize_tamam", init_sonuc)

            oturum_sonuc = self._istek_gonder_ve_bekle(
                "session/new",
                {"cwd": str(self.kok_dizin), "mcpServers": []},
            )
            self.oturum_id = oturum_sonuc.get("sessionId")
            self._olay_ekle("session_new_tamam", {"sessionId": self.oturum_id})
            print(f"[ÇEKİRDEK] Oturum başlatıldı: {self.oturum_id} ({self.ajan_adi})\n")

            prompt_sonuc = self._istek_gonder_ve_bekle(
                "session/prompt",
                {
                    "sessionId": self.oturum_id,
                    "prompt": [{"type": "text", "text": gorev}],
                },
            )
            self._gelen_mesajlari_isle(bekleme_sn=0.05)

            self.kayit["stop_reason"] = prompt_sonuc.get("stopReason") if isinstance(prompt_sonuc, dict) else None
            self.kayit["yanit_ozeti"] = "".join(self.ajan_metni).strip()
            self.kayit["durum"] = "tamamlandi"
            print("\n\n[ÇEKİRDEK] Ajan görevi tamamladı.")
        except Exception as exc:
            self.kayit["durum"] = "hata"
            self.kayit["hata"] = str(exc)
            raise
        finally:
            self.kayit["oturum_bitis"] = simdi_iso()
            self.kapat()

        return self.kayit

    def kapat(self) -> None:
        if self._proc and self._proc.poll() is None:
            try:
                if self._proc.stdin:
                    self._proc.stdin.close()
                self._proc.wait(timeout=5)
            except Exception:
                self._proc.terminate()


def ayar_yukle(yol: Path) -> dict[str, Any]:
    with open(yol, encoding="utf-8") as f:
        return json.load(f)


def log_kaydet(kayit: dict[str, Any], log_dizini: Path) -> Path:
    log_dizini.mkdir(parents=True, exist_ok=True)
    damga = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    hedef = log_dizini / f"oturum_{kayit['ajan']}_{damga}.json"
    hedef.write_text(json.dumps(kayit, ensure_ascii=False, indent=2), encoding="utf-8")
    return hedef


def main() -> int:
    kok = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Grup Z Çekirdek (Zed ACP Orkestratörü)")
    parser.add_argument("--config", default=str(kok / "config.json"), help="Ayar dosyası yolu")
    parser.add_argument("--ajan", default=None, help="config.json içindeki ajan anahtarı (claude, vibe, codex, gemini)")
    parser.add_argument("--gorev", default=None, help="Ajana verilecek görev metni")
    parser.add_argument("--onay-modu", choices=["sor", "otomatik"], default=None, help="İzin onay modu")
    args = parser.parse_args()

    ayar = ayar_yukle(Path(args.config))
    ajan_key = args.ajan or ayar["varsayilan_ajan"]
    if ajan_key not in ayar["ajanlar"]:
        print(f"[HATA] Tanımsız ajan: {ajan_key}. Seçenekler: {list(ayar['ajanlar'].keys())}")
        return 1

    ajan_ayar = ayar["ajanlar"][ajan_key]
    gorev = args.gorev or ayar["varsayilan_gorev"]
    onay_modu = args.onay_modu or ayar.get("onay_modu", "sor")
    log_dizini = kok / ayar.get("oturum_kayit_dizini", "logs")

    cekirdek = AcpCekirdek(
        kok_dizin=kok,
        komut=ajan_ayar["komut"],
        argumanlar=ajan_ayar.get("argumanlar", []),
        ajan_adi=ajan_key,
        onay_modu=onay_modu,
        zaman_asimi_sn=int(ayar.get("zaman_asimi_sn", 180)),
    )

    try:
        kayit = cekirdek.calistir(gorev)
        log_yolu = log_kaydet(kayit, log_dizini)
        print(f"[ÇEKİRDEK] Oturum kaydı kaydedildi -> {log_yolu}")
        return 0
    except Exception as exc:
        log_yolu = log_kaydet(cekirdek.kayit, log_dizini)
        print(f"\n[ÇEKİRDEK HATA] {exc}")
        print(f"[ÇEKİRDEK] Hata oturum kaydı -> {log_yolu}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
