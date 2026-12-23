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

import arayuz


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
        olay_dinleyici: Any = None,
        web_channel: Any = None,
    ) -> None:
        self.kok_dizin = kok_dizin.resolve()
        self.komut = komut
        self.argumanlar = argumanlar
        self.ajan_adi = ajan_adi
        self.onay_modu = onay_modu
        self.zaman_asimi_sn = zaman_asimi_sn
        # Zincir modunda birleşik oturum kaydına (oturum.jsonl) olay yazan geri çağrı.
        self.olay_dinleyici = olay_dinleyici
        self.web_channel = web_channel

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

    def _dinleyici_bildir(self, olay: dict[str, Any]) -> None:
        if self.olay_dinleyici is not None:
            try:
                self.olay_dinleyici(olay)
            except Exception:
                pass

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
        for anahtar in (
            "OPENAI_API_KEY",
            "ANTHROPIC_API_KEY",
            "MISTRAL_API_KEY",
            "GEMINI_API_KEY",
            "GOOGLE_API_KEY",
            "MISTRAL_TOKEN",
        ):
            env.pop(anahtar, None)
        env.setdefault("PYTHONIOENCODING", "utf-8")
        env.setdefault("PYTHONUTF8", "1")
        # .venv varsa yolu alt sürecin PATH'inin en başına ekle: ajan betikleri
        # böylece her işletim sisteminde .venv'deki Python ve paketleri kullanır.
        venv_bin = self.kok_dizin / ".venv" / ("Scripts" if os.name == "nt" else "bin")
        if venv_bin.is_dir():
            env["PATH"] = str(venv_bin) + os.pathsep + env.get("PATH", "")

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
            self._dinleyici_bildir(
                {"olay": "arac_cagrisi", "ajan": self.ajan_adi, "arac": bilgi["baslik"] or bilgi["kategori"],
                 "tur": bilgi["tur"], "girdi": bilgi["girdi"], "durum": bilgi["durum"]}
            )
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
        print(f"  Tür   : {arac.get('kind', 'bilinmiyor')}")
        if girdi:
            print(f"  Girdi : {json.dumps(girdi, ensure_ascii=False)}")

        if self.web_channel is not None:
            request_key = self.web_channel.key_for(req_id)
            try:
                request_key = self.web_channel.permission_request(
                    req_id,
                    agent=self.ajan_adi,
                    title=baslik,
                    details=maskele(json.dumps(girdi, ensure_ascii=False, default=str)),
                    options=secenekler,
                )
                decision = self.web_channel.wait_decision(
                    req_id, timeout=arayuz.WEB_PERMISSION_TIMEOUT_SEC, request_key=request_key
                )
            except Exception:
                decision = "reddet"
            izin_ver = decision == "onayla"
            self.web_channel.emit(
                "permission_result", request_key=request_key, decision=decision
            )
        elif self.onay_modu == "otomatik":
            izin_ver = True
            print("  Karar : Otomatik onay verildi (--onay-modu otomatik)")
        else:
            cevap = input("  Bu aracın çalışmasına izin verilsin mi? [e/h]: ").strip().lower()
            izin_ver = cevap in ("e", "evet", "y", "yes")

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
        self._dinleyici_bildir(
            {"olay": "izin", "ajan": self.ajan_adi, "arac": baslik, "tur": arac.get("kind"),
             "girdi": girdi, "karar": "onaylandi" if izin_ver else "reddedildi"}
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
                cevap = input("  terminal/create komutuna izin verilsin mi? [e/h]: ").strip().lower()
                if cevap not in ("e", "evet", "y", "yes"):
                    self._gonder(
                        {
                            "jsonrpc": "2.0",
                            "id": req_id,
                            "error": {"code": -32000, "message": "terminal/create izni reddedildi"},
                        }
                    )
                    return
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
                self._dinleyici_bildir(
                    {"olay": "terminal", "ajan": self.ajan_adi, "komut": cmd, "cwd": str(cwd)}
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


# ---------------------------------------------------------------------------
# İnşa Haftası 2: maskeleme, sözleşme doğrulama ve zincir orkestratörü
# ---------------------------------------------------------------------------

import re  # noqa: E402


_MASKE_DESENLERI = [
    (re.compile(r"[A-Za-z]:\\Users\\[^\\/\s\"']+"), r"C:\\Users\\***"),
    (re.compile(r"/[ch]/Users/[^/\s\"']+"), "/c/Users/***"),
    (re.compile(r"/home/[^/\s\"']+"), "/home/***"),
    (re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"), "***@***"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]+"), r"\1***"),
    (
        re.compile(r"(?i)((?:token|api[_-]?key|sifre|password|authorization|user_?id|organization_?id)(\s*[:=]\s*)\"?)[^,\s\"'}]+"),
        r"\1\2***",
    ),
    # İH3 ekleme: macOS yerel yolu (/Users/<ad> → /Users/***)
    (re.compile(r"/Users/[^/\s\"']+"), "/Users/***"),
    # İH3 ekleme: JSON anahtar değerleri userId / organizationId / email (string değer)
    (
        re.compile(r"(?i)(\"(?:user_?id|organization_?id|email)\"\s*:\s*\")([^\"]+)"),
        r"\1***",
    ),
]


def maskele(metin: str) -> str:
    """Kayıt metninden kullanıcı yolları, e-posta, token ve kimlik bilgilerini maskeler."""
    sonuc = metin
    for desen, yerine in _MASKE_DESENLERI:
        sonuc = desen.sub(yerine, sonuc)
    return sonuc


_ZARF_ZORUNLU = ["mesaj_id", "gonderen", "alici", "asama", "zaman", "kaynak", "icerik", "durum"]
_RED_ZORUNLU = ["mesaj_id", "gonderen", "alici", "durum", "hedef_ajan", "gerekce", "sorunlu_alanlar", "zaman"]


def cikti_dogrula(cikti_yolu: Path, beklenen_ajan: str) -> str | None:
    """Ajan çıktısını docs/mesaj-bicimi.md sözleşmesine göre denetler.

    Uyumsuzlukta hangi alanın neden uymadığını açıklayan hata metni döndürür;
    çıktı uyumluysa None döndürür.
    """
    ajan_etiketi = f"Ajan '{beklenen_ajan}' çıktısı ({cikti_yolu})"
    if not cikti_yolu.exists():
        return f"{ajan_etiketi}: dosya oluşturulmadı — ajan çıktı yazmadan bitti (zorunlu alan: dosya)"
    try:
        veri = json.loads(cikti_yolu.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return f"{ajan_etiketi}: JSON okunamadı ({exc}) — zorunlu alan: geçerli JSON"
    if not isinstance(veri, dict):
        return f"{ajan_etiketi}: kök bir JSON nesnesi değil (gelen: {type(veri).__name__})"

    durum = veri.get("durum")
    if durum not in ("kabul", "onay", "red"):
        return f"{ajan_etiketi}: durum alanı sözleşmeye uymuyor (beklenen: 'kabul', 'onay' veya 'red', gelen: {durum!r})"

    zorunlu = _RED_ZORUNLU if durum == "red" else _ZARF_ZORUNLU
    eksik = [alan for alan in zorunlu if veri.get(alan) in (None, "", [], {})]
    if eksik:
        return f"{ajan_etiketi}: zorunlu alanlar boş veya eksik: {', '.join(eksik)}"

    if veri.get("gonderen") != beklenen_ajan:
        return (
            f"{ajan_etiketi}: gonderen alanı uymuyor "
            f"(beklenen: '{beklenen_ajan}', gelen: {veri.get('gonderen')!r})"
        )

    if durum == "red":
        hedef = veri.get("hedef_ajan")
        if hedef not in ("ajan1", "ajan2", "ajan3"):
            return (
                f"{ajan_etiketi}: hedef_ajan alanı uymuyor "
                f"(beklenen: 'ajan1'|'ajan2'|'ajan3', gelen: {hedef!r})"
            )
        if not isinstance(veri.get("sorunlu_alanlar"), list):
            return f"{ajan_etiketi}: sorunlu_alanlar bir liste olmalı (gelen: {veri.get('sorunlu_alanlar')!r})"
    else:
        if not isinstance(veri.get("icerik"), dict):
            return f"{ajan_etiketi}: icerik bir JSON nesnesi olmalı (gelen: {veri.get('icerik')!r})"

    return None


def zincir_promptu_olustur(
    ajan_adi: str,
    skill_yollari: list[str],
    is_metni: str,
    girdi_yolu: str | None,
    cikti_yolu: str,
    tur: int,
    red_verisi: dict[str, Any] | None,
) -> str:
    """Ajana ACP session/prompt ile gönderilen görev metnini kurar."""
    satirlar = [
        f"AJAN_ADIN: {ajan_adi}",
        f"TUR: {tur}",
        f"CIKTI_DOSYASI: {cikti_yolu}",
        f"SKILL_DOSYALARI: {', '.join(skill_yollari) if skill_yollari else 'yok'}",
        "",
        "Sen bir çok ajanlı veri hattındaki tek bir ajansın. Şu adımları izle:",
        f"1) Şu dosyaları oku ve talimatlarını birebir izle: {', '.join(skill_yollari) if skill_yollari else '(skill yok, betik talimatlarını izle)'}",
        "2) docs/mesaj-bicimi.md şemasına uygun JSON üret.",
        f"3) Çıktıyı MUTLAKA şu dosyaya yaz: {cikti_yolu}",
        "",
        f"GÖREV: {is_metni}",
        f"GİRDİ: {girdi_yolu if girdi_yolu else '(girdi yok; ilk ajan sensin)'}",
        "",
        "ÇIKTI SÖZLEŞMESİ (zorunlu):",
        '- durum "kabul" için zorunlu alanlar: mesaj_id, gonderen, alici, asama, zaman (ISO 8601), kaynak, icerik (nesne), durum',
        f'- gonderen değeri "{ajan_adi}" olmalı.',
        '- durum "red" için zorunlu alanlar: mesaj_id, gonderen, alici, durum="red", hedef_ajan ("ajan1"|"ajan2"|"ajan3"), gerekce (somut ve ölçülebilir), sorunlu_alanlar (liste: alan/beklenen/gelen), zaman',
        "- Gerekçesiz red geçersizdir.",
    ]
    if red_verisi is not None:
        satirlar += [
            "",
            "GERİ GÖNDERME DÜZELTMESİ: İş sana bir denetçi ajan tarafından red edildi.",
            f"RED gerekçesi: {red_verisi.get('gerekce')}",
            f"RED sorunlu alanlar: {json.dumps(red_verisi.get('sorunlu_alanlar'), ensure_ascii=False)}",
            "Bu sorunları gidererek çıktıyı yeniden üret.",
        ]
    return "\n".join(satirlar)


class ZincirOrkestrator:
    """Ajan 1 -> Ajan 2 -> Ajan 3 zincirini Zed ACP ile sırayla çalıştırır.

    - Her ajan için ayrı ACP oturumu (alt süreç) açar; çıktıyı runs/<oturum-id>/ altına alır.
    - Red zarfında hedef ajanı gerekçeyle yeniden çalıştırır; üst sınırı ayardan alır.
    - Tüm araç izlerini runs/<oturum-id>/oturum.jsonl tek kayıtta toplar (maskeli).
    """

    def __init__(
        self,
        kok_dizin: Path,
        ayar: dict[str, Any],
        is_metni: str,
        arac_key: str,
        onay_modu: str | None = None,
        web_channel: Any = None,
    ) -> None:
        self.kok = kok_dizin.resolve()
        self.ayar = ayar
        self.is_metni = is_metni
        self.arac_key = arac_key
        self.onay_modu = onay_modu or ayar.get("onay_modu", "sor")
        self.max_geri = int(ayar.get("max_geri_gonderme", 2))
        self.zincir: list[dict[str, Any]] = ayar["ajan_zinciri"]
        self.oturum_id = f"kosu-{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        kosu_dizini = self.kok / ayar.get("kosu_dizini", "runs")
        self.oturum_dizini = kosu_dizini / self.oturum_id
        self.jsonl_yolu = self.oturum_dizini / "oturum.jsonl"
        self._jsonl_kilit = threading.Lock()
        self.adlar = [z["ad"] for z in self.zincir]
        self.web_channel = web_channel

    def _web_event(self, event_type: str, **data: Any) -> None:
        if self.web_channel is not None:
            self.web_channel.emit(event_type, **data)

    # -- birleşik kayıt ----------------------------------------------------
    def log(self, olay: dict[str, Any]) -> None:
        olay.setdefault("zaman", simdi_iso())
        olay.setdefault("oturum_id", self.oturum_id)
        self.oturum_dizini.mkdir(parents=True, exist_ok=True)
        satir = maskele(json.dumps(olay, ensure_ascii=False))
        with self._jsonl_kilit:
            with open(self.jsonl_yolu, "a", encoding="utf-8") as f:
                f.write(satir + "\n")

    def _ajan_olay_dinleyici(self, ajan_adi: str, durum_bilgisi: dict[str, int]):
        def dinle(olay: dict[str, Any]) -> None:
            self.log({**olay, "ajan": ajan_adi, **durum_bilgisi})
        return dinle

    def _goreli_yol(self, yol: Path) -> str:
        """Depo içindeyse göreli, dışındaysa (test geçici dizinleri) mutlak yol döndürür."""
        try:
            return yol.resolve().relative_to(self.kok).as_posix()
        except ValueError:
            return yol.resolve().as_posix()

    # -- zincir --------------------------------------------------------------
    def calistir(self) -> dict[str, Any]:
        """Zinciri yürütür; sonucu {'durum', 'mesaj', 'cikti', ...} olarak döndürür."""
        for ad in self.adlar:
            self._web_event("status", agent=ad, status="Bekliyor")
        arac_ayar = self.ayar["ajanlar"][self.arac_key]
        self.log({"olay": "kosu_basladi", "is": self.is_metni, "arac": self.arac_key,
                  "onay_modu": self.onay_modu, "max_geri_gonderme": self.max_geri})
        print(f"[ÇEKİRDEK] Oturum: runs/{self.oturum_id} | araç: {self.arac_key} | üst sınır: {self.max_geri}")

        sira = 0
        denemeler: dict[str, int] = {ad: 0 for ad in self.adlar}
        geri_sayac = 0
        girdi_yolu: str | None = None
        red_verisi: dict[str, Any] | None = None
        son_cikti: Path | None = None

        try:
            while sira < len(self.zincir):
                ajan = self.zincir[sira]
                ad = ajan["ad"]
                self._web_event("status", agent=ad, status="Çalışıyor")
                denemeler[ad] += 1
                durum_bilgisi = {"tur": denemeler[ad], "geri_gonderme": geri_sayac}

                arayuz.ilerleme_yaz(ad, sira + 1, len(self.zincir), denemeler[ad], geri_sayac, self.max_geri)
                if red_verisi is not None:
                    arayuz.red_bilgisi_yaz(red_verisi)

                cikti_yolu = self.oturum_dizini / ajan.get("cikti", f"{ad}.json")
                gorev = zincir_promptu_olustur(
                    ad,
                    ajan.get("skill") or [],
                    self.is_metni,
                    girdi_yolu,
                    self._goreli_yol(cikti_yolu),
                    denemeler[ad],
                    red_verisi,
                )

                cekirdek = AcpCekirdek(
                    kok_dizin=self.kok,
                    komut=arac_ayar["komut"],
                    argumanlar=arac_ayar.get("argumanlar", []),
                    ajan_adi=ad,
                    onay_modu=self.onay_modu,
                    zaman_asimi_sn=int(self.ayar.get("zaman_asimi_sn", 180)),
                    olay_dinleyici=self._ajan_olay_dinleyici(ad, durum_bilgisi),
                    web_channel=self.web_channel,
                )
                try:
                    kayit = cekirdek.calistir(gorev)
                    log_yolu = log_kaydet(kayit, self.kok / self.ayar.get("oturum_kayit_dizini", "logs"))
                    self.log({"olay": "ajan_kayit", "ajan": ad, "kayit_yolu": log_yolu.name,
                              "durum": kayit.get("durum")})
                except Exception as exc:
                    self._web_event("status", agent=ad, status="Reddedildi", message=maskele(str(exc)))
                    self.log({"olay": "ajan_hatasi", "ajan": ad, "hata": str(exc)})
                    return {"durum": "hata", "mesaj": f"Ajan '{ad}' ACP oturumu başarısız: {exc}",
                            "cikti": cikti_yolu, "oturum_dizini": self.oturum_dizini}

                hata = cikti_dogrula(cikti_yolu, ad)
                if hata is not None:
                    self._web_event("status", agent=ad, status="Reddedildi", message=maskele(hata))
                    self.log({"olay": "sozlesme_hatasi", "ajan": ad, "mesaj": hata})
                    return {"durum": "sozlesme_hatasi", "mesaj": f"[SÖZLEŞME HATASI] {hata}",
                            "cikti": cikti_yolu, "oturum_dizini": self.oturum_dizini}

                try:
                    veri = json.loads(cikti_yolu.read_text(encoding="utf-8"))
                except Exception as exc:
                    self._web_event("status", agent=ad, status="Reddedildi", message=maskele(str(exc)))
                    raise
                if veri.get("durum") == "red":
                    self._web_event("status", agent=ad, status="Reddedildi", message=maskele(str(veri.get("gerekce", ""))))
                else:
                    self._web_event("status", agent=ad, status="Tamamlandı")
                son_cikti = cikti_yolu
                self.log({"olay": "ajan_cikti", "ajan": ad, "cikti": self._goreli_yol(cikti_yolu),
                          "durum": veri.get("durum")})

                if veri.get("durum") == "red":
                    if geri_sayac >= self.max_geri:
                        mesaj = (
                            f"[ÜST SINIR] Geri gönderme üst sınırına ulaşıldı ({self.max_geri} tur) ve "
                            f"'{ad}' işi yine red etti. Program çökmeden durduruldu.\n"
                            f"  Son gerekçe: {veri.get('gerekce')}\n"
                            f"  Son durum   : zincir '{ad}' çıktısında kaldı "
                            f"(tur {denemeler[ad]}, geri gönderme {geri_sayac}/{self.max_geri}).\n"
                            f"  Çıktılar    : {self.oturum_dizini}"
                        )
                        self.log({"olay": "ust_sinir_durusu", "ajan": ad, "gerekce": veri.get("gerekce"),
                                  "tur": denemeler[ad], "geri_gonderme": geri_sayac})
                        return {"durum": "ust_sinir_asildi", "mesaj": mesaj, "cikti": cikti_yolu,
                                "oturum_dizini": self.oturum_dizini}
                    geri_sayac += 1
                    hedef = veri.get("hedef_ajan")
                    if hedef not in self.adlar:
                        mesaj = (
                            f"[YÖNLENDİRME HATASI] '{ad}' red zarfındaki hedef_ajan zincirde yok: {hedef!r}. "
                            f"Zincir durduruldu (çökmedi)."
                        )
                        self.log({"olay": "hedef_ajan_hatasi", "ajan": ad, "hedef_ajan": hedef})
                        return {"durum": "yönlendirme_hatasi", "mesaj": mesaj, "cikti": cikti_yolu,
                                "oturum_dizini": self.oturum_dizini}
                    sira = self.adlar.index(hedef)
                    red_verisi = veri
                    girdi_yolu = None if hedef == self.adlar[0] else girdi_yolu
                    continue

                red_verisi = None
                girdi_yolu = self._goreli_yol(cikti_yolu)
                sira += 1

            sonuc_veri = json.loads(son_cikti.read_text(encoding="utf-8")) if son_cikti else {}
            self.log({"olay": "kosu_tamamlandi", "cikti": str(son_cikti)})
            return {"durum": "tamamlandi", "mesaj": "Zincir uçtan uca tamamlandı.",
                    "cikti": son_cikti, "veri": sonuc_veri, "oturum_dizini": self.oturum_dizini,
                    "geri_gonderme": geri_sayac}
        finally:
            self.log({"olay": "kosu_sonlandi", "zaman": simdi_iso()})


def main() -> int:
    kok = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Grup Z Çekirdek (Zed ACP Orkestratörü)")
    parser.add_argument("--config", default=str(kok / "config.json"), help="Ayar dosyası yolu")
    parser.add_argument("--ajan", "--arac", dest="ajan", default=None,
                        help="config.json içindeki araç anahtarı (vibe, claude, codex, gemini)")
    parser.add_argument("--is", "--gorev", dest="gorev", default=None, help="Ajana verilecek iş metni")
    parser.add_argument("--onay-modu", choices=["sor", "otomatik"], default=None, help="İzin onay modu")
    parser.add_argument("--tek", action="store_true",
                        help="Eski tek ajan modu (zincir yerine yalnızca bir ACP oturumu)")
    parser.add_argument("--web-ipc-dir", default=None,
                        help="Web GUI IPC dizini (yalnızca arayüz başlatır)")
    args = parser.parse_args()

    ayar = ayar_yukle(Path(args.config))
    onay_modu = args.onay_modu or ayar.get("onay_modu", "sor")
    web_channel = arayuz.WebIpcChannel(Path(args.web_ipc_dir)) if args.web_ipc_dir else None

    if args.tek:
        return _tek_ajan_kos(kok, ayar, args, onay_modu, web_channel=web_channel)

    # Zincir modu: etkileşimli girdi yalnızca parametre verilmediğinde sorulur.
    gorev = args.gorev
    arac_key = args.ajan
    if gorev is None and sys.stdin.isatty():
        import arayuz as arayuz_modul
        gorev = arayuz_modul.is_girisi(ayar)
        arac_key = arayuz_modul.arac_secimi(ayar)
    gorev = gorev or ayar.get("varsayilan_gorev", "")
    arac_key = arac_key or ayar.get("varsayilan_arac") or ayar.get("varsayilan_ajan")

    if arac_key not in ayar["ajanlar"]:
        print(f"[HATA] Tanımsız araç: {arac_key}. Seçenekler: {list(ayar['ajanlar'].keys())}")
        return 1

    zincir = ZincirOrkestrator(kok, ayar, gorev, arac_key, onay_modu, web_channel=web_channel)
    sonuc = zincir.calistir()
    print(sonuc["mesaj"])
    if sonuc["durum"] == "tamamlandi" and isinstance(sonuc.get("veri"), dict):
        arayuz.sonuc_goster(sonuc["cikti"], sonuc["veri"])
    print(f"[ÇEKİRDEK] Birleşik oturum kaydı -> {zincir.jsonl_yolu}")
    return 0 if sonuc["durum"] == "tamamlandi" else 1


def _tek_ajan_kos(
    kok: Path, ayar: dict[str, Any], args: argparse.Namespace, onay_modu: str, web_channel: Any = None
) -> int:
    """Eski davranış: tek ajanlık ACP oturumu (IH1 iskeleti, geriye uyum için korunur)."""
    ajan_key = args.ajan or ayar.get("varsayilan_ajan")
    if ajan_key not in ayar["ajanlar"]:
        print(f"[HATA] Tanımsız ajan: {ajan_key}. Seçenekler: {list(ayar['ajanlar'].keys())}")
        return 1

    ajan_ayar = ayar["ajanlar"][ajan_key]
    gorev = args.gorev or ayar.get("varsayilan_gorev", "")
    log_dizini = kok / ayar.get("oturum_kayit_dizini", "logs")

    cekirdek = AcpCekirdek(
        kok_dizin=kok,
        komut=ajan_ayar["komut"],
        argumanlar=ajan_ayar.get("argumanlar", []),
        ajan_adi=ajan_key,
        onay_modu=onay_modu,
        zaman_asimi_sn=int(ayar.get("zaman_asimi_sn", 180)),
        web_channel=web_channel,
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
