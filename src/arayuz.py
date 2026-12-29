#!/usr/bin/env python3
"""Grup Z Arayüz: etkileşimli terminal bileşenleri (İnşa Haftası 2).

Dört bileşen burada yoğunlaşır:
(a) iş girişi ve araç seçimi, (b) canlı ilerleme satırı, (c) izin onay ekranı
(izin kararı src/cekirdek.py içinde verilir), (d) sonuç ekranı.
"""

from __future__ import annotations

import hashlib
import html
import json
import math
import os
import re
import signal
import subprocess
import tempfile
import threading
import time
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
    if "opencode" in ayar.get("ajanlar", {}) and "opencode" not in liste:
        liste = [*liste, "opencode"]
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
WEB_PERMISSION_TIMEOUT_SEC = 60


def _ipc_write(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, default=str), encoding="utf-8")
    temp.replace(path)


def write_ipc_decision(directory: Path, request_key: str, decision: str, request_id: Any = None) -> None:
    if not re.fullmatch(r"[0-9a-f]{16}", request_key):
        raise ValueError("geçersiz istek anahtarı")
    if decision not in ("onayla", "reddet"):
        raise ValueError("geçersiz karar")
    payload: dict[str, Any] = {"decision": decision}
    if request_id is not None:
        payload["request_id"] = str(request_id)
    _ipc_write(directory / f"decision-{request_key}.json", payload)


class WebIpcChannel:
    """Web GUI ile çekirdek arasında gerçek olay ve karar dosyalarını paylaşır."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._sequence = 0

    @staticmethod
    def key_for(request_id: Any) -> str:
        return hashlib.sha256(str(request_id).encode("utf-8")).hexdigest()[:16]

    def emit(self, event_type: str, **data: Any) -> None:
        with self._lock:
            self._sequence += 1
            name = f"event-{self._sequence:06d}-{uuid.uuid4().hex[:8]}.json"
            try:
                _ipc_write(self.directory / name, {"type": event_type, **data})
            except OSError:
                pass

    def permission_request(self, request_id: Any, **data: Any) -> str:
        # Her izin isteği için benzersiz anahtar üret; ajanın tekrarlayan
        # request_id değerleri eski karar dosyalarıyla eşleşmesin.
        key = self.key_for(f"{request_id}:{uuid.uuid4().hex}")
        stale = self.directory / f"decision-{key}.json"
        try:
            stale.unlink()
        except OSError:
            pass
        self.emit("permission", request_key=key, request_id=str(request_id), **data)
        return key

    def wait_decision(self, request_id: Any, timeout: float = WEB_PERMISSION_TIMEOUT_SEC, request_key: str | None = None) -> str:
        key = request_key if request_key is not None else self.key_for(request_id)
        decision_path = self.directory / f"decision-{key}.json"
        deadline = time.monotonic() + timeout
        while True:
            if not self.directory.exists() or (self.directory / "shutdown.json").exists():
                return "reddet"
            if decision_path.exists():
                try:
                    data = json.loads(decision_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    data = None
                # Karar tek kullanımlıktır: okunduktan sonra dosya silinir;
                # silinemiyorsa fail-closed olarak reddet.
                try:
                    decision_path.unlink()
                except OSError:
                    return "reddet"
                if not isinstance(data, dict) or not data:
                    return "reddet"
                # Karar dosyasında request_id yazılıysa eşleşmesi şarttır.
                if data.get("request_id") is not None and data.get("request_id") != str(request_id):
                    return "reddet"
                return "onayla" if data.get("decision") == "onayla" else "reddet"
            if time.monotonic() >= deadline:
                return "reddet"
            time.sleep(0.05)

    def shutdown(self) -> None:
        try:
            _ipc_write(self.directory / "shutdown.json", {"shutdown": True})
        except OSError:
            pass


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
<form id="baslat-form">
<label>Sipariş CSV: <input type="file" name="csv" accept=".csv"></label>
<label>Sipariş fiyat eşiği (%): <input type="number" name="price_threshold" value="10" step="any" min="0"></label>
<label>Emtia hareket eşiği (%): <input type="number" name="commodity_threshold" value="15" step="any" min="0"></label>
<button type="submit">Başlat</button>
</form>
<form id="iptal-form"><button type="submit">İptal</button></form>
<div>Ajan 1: <span id="status-ajan1">Bekliyor</span></div>
<div>Ajan 2: <span id="status-ajan2">Bekliyor</span></div>
<div>Ajan 3: <span id="status-ajan3">Bekliyor</span></div>
<div id="permission-card"></div>
<h2>Sonuçlar</h2>
<div id="sonuc"></div>
<div id="status">__STATUS__</div>
<script>
function durumYaz(mesaj) {
    document.getElementById("status").textContent = mesaj;
}
function kararVer(key, karar) {
    fetch("/permission/" + encodeURIComponent(key) + "/" + karar, {method: "POST"})
        .then(olaylariYukle)
        .catch(() => durumYaz("Karar gönderilemedi."));
}
function baslat(event) {
    event.preventDefault();
    const form = document.getElementById("baslat-form");
    durumYaz("Başlatılıyor...");
    fetch("/start", {method: "POST", body: new FormData(form)})
        .then((response) => response.json())
        .then((data) => {
            if (data.error) {
                durumYaz("Hata: " + data.error);
            } else {
                durumYaz("Başlatıldı (pid: " + data.pid + ").");
                olaylariYukle();
            }
        })
        .catch(() => durumYaz("Başlatma isteği gönderilemedi."));
}
function iptal(event) {
    event.preventDefault();
    fetch("/cancel", {method: "POST"})
        .then((response) => response.json())
        .then(() => {
            durumYaz("İptal isteği gönderildi.");
            olaylariYukle();
        })
        .catch(() => durumYaz("İptal isteği gönderilemedi."));
}
document.getElementById("baslat-form").addEventListener("submit", baslat);
document.getElementById("iptal-form").addEventListener("submit", iptal);

function sonucYaz(sonuc) {
    const kok = document.getElementById("sonuc");
    kok.replaceChildren();
    function bolum(baslik) {
        const h = document.createElement("h3");
        h.textContent = baslik;
        kok.appendChild(h);
        const p = document.createElement("p");
        kok.appendChild(p);
        return p;
    }
    function liste(p, satirlar) {
        const ul = document.createElement("ul");
        for (const s of satirlar) {
            const li = document.createElement("li");
            li.textContent = s;
            ul.appendChild(li);
        }
        p.appendChild(ul);
    }
    function alanVar(kayit, alan) {
        return kayit && kayit[alan] !== undefined && kayit[alan] !== null && kayit[alan] !== "";
    }
    function degerVeyaVeriYok(kayit, alanlar, fallback) {
        for (const alan of alanlar) {
            if (alanVar(kayit, alan)) return kayit[alan];
        }
        return fallback !== undefined && fallback !== null && fallback !== "" ? fallback : "veri yok";
    }
    function kaynakZaman(kayit, genelZaman) {
        const kaynak = degerVeyaVeriYok(kayit, ["kaynak"]);
        const zaman = degerVeyaVeriYok(kayit, ["uretim_zamani", "zaman", "tarih"], genelZaman);
        return "kaynak: " + kaynak + " | zaman: " + zaman;
    }
    function emtiaFiyati(kayit) {
        return degerVeyaVeriYok(kayit, ["birim_fiyat", "birim_fiyat_usd"]);
    }
    const a1 = sonuc.ajan1 || {};
    const p1 = bolum("Ajan 1 özeti");
    if (typeof a1 === "string") {
        p1.textContent = "Ajan 1: " + a1;
    } else {
        const satirlar = [];
        for (const k of a1.kurlar || []) {
            const kayit = k || {};
            satirlar.push(
                degerVeyaVeriYok(kayit, ["para_birimi"]) + ": alis " +
                degerVeyaVeriYok(kayit, ["alis"]) + " / satis " +
                degerVeyaVeriYok(kayit, ["satis"]) + " | " +
                kaynakZaman(kayit, a1.zaman)
            );
        }
        for (const e of a1.emtialar || []) {
            const kayit = e || {};
            satirlar.push(
                degerVeyaVeriYok(kayit, ["emtia_adi"]) + ": " +
                emtiaFiyati(kayit) + " " + degerVeyaVeriYok(kayit, ["birim"]) +
                " | " + kaynakZaman(kayit, a1.zaman)
            );
        }
        for (const l of a1.limanlar || []) {
            const kayit = l || {};
            satirlar.push(
                degerVeyaVeriYok(kayit, ["liman_adi"]) + ": " +
                degerVeyaVeriYok(kayit, ["durum"]) + " | " +
                kaynakZaman(kayit, a1.zaman)
            );
        }
        liste(p1, satirlar.length ? satirlar : ["veri yok"]);
    }
    const a2 = sonuc.ajan2;
    const p2 = bolum("Ajan 2 özeti");
    if (typeof a2 === "string") {
        p2.textContent = "Ajan 2: " + a2;
    } else {
        const satirlar = [
            "Toplam baz maliyet: " + a2.toplam_baz_maliyet_tl + " TL",
            "Toplam uyarlanmış maliyet: " + a2.toplam_uyarlanmis_maliyet_tl + " TL",
            "Fark (uyarlanmış - baz): " + a2.fark_tl + " TL",
            "Döviz maruziyet oranı: " + a2.doviz_maruziyet_orani
        ];
        for (const [ad, sayi] of Object.entries(a2.tedarikci_sayilari || {})) satirlar.push("Önerilen tedarikçi: " + ad + " (" + sayi + " sipariş)");
        liste(p2, satirlar);
    }
    const a3 = sonuc.ajan3;
    const p3 = bolum("Ajan 3 kararı");
    if (typeof a3 === "string") {
        p3.textContent = "Ajan 3: " + a3;
    } else {
        const rozet = document.createElement("p");
        rozet.textContent = "Karar: " + String(a3.durum || "veri yok").toUpperCase();
        p3.appendChild(rozet);
        if (a3.gerekce) {
            const g = document.createElement("p");
            g.textContent = "Gerekçe: " + a3.gerekce;
            p3.appendChild(g);
        }
        if (a3.rapor) {
            const r = document.createElement("pre");
            r.textContent = a3.rapor;
            p3.appendChild(r);
        }
    }
    if (a3 && typeof a3 !== "string") {
        const riskRenkleri = { dusuk: "green", orta: "yellow", yuksek: "red" };
        const riskEtiketleri = { dusuk: "Düşük", orta: "Orta", yuksek: "Yüksek" };
        const riskKey = String(a3.risk_durumu || "").toLowerCase();
        const riskRengi = Object.prototype.hasOwnProperty.call(riskRenkleri, riskKey) ? riskRenkleri[riskKey] : null;
        const uyarilar = Array.isArray(a3.uyarilar) ? a3.uyarilar : [];
        if (riskRengi || uyarilar.length) {
            const pUyarilar = bolum("Uyarılar");
            if (riskRengi) {
                const riskSatiri = document.createElement("p");
                const riskEtiketi = document.createElement("span");
                riskEtiketi.textContent = "Risk: " + riskEtiketleri[riskKey];
                riskEtiketi.style.backgroundColor = riskRengi;
                riskEtiketi.style.color = riskKey === "orta" ? "black" : "white";
                riskSatiri.appendChild(riskEtiketi);
                pUyarilar.appendChild(riskSatiri);
            }
            if (!uyarilar.length) {
                const yok = document.createElement("p");
                yok.textContent = "uyarı yok";
                pUyarilar.appendChild(yok);
            } else {
                const ul = document.createElement("ul");
                for (const u of uyarilar) {
                    if (!u || typeof u !== "object") continue;
                    const li = document.createElement("li");
                    li.textContent =
                        "Sipariş: " + (u.siparis_no ?? "") +
                        " | Neden: " + (u.neden ?? "") +
                        " | Etki: " + (u.etki_tl ?? "") + " TL" +
                        " | Öneri: " + (u.oneri ?? "");
                    ul.appendChild(li);
                }
                pUyarilar.appendChild(ul);
            }
        }
    }
}

async function olaylariYukle() {
    try {
        const response = await fetch("/events", {cache: "no-store"});
        if (!response.ok) throw new Error("http");
        const data = await response.json();
        for (const [agent, status] of Object.entries(data.status || {})) {
            const element = document.getElementById("status-" + agent);
            if (element) element.textContent = status;
        }
        const card = document.getElementById("permission-card");
        card.replaceChildren();
        for (const request of data.permissions || []) {
            const box = document.createElement("div");
            const title = document.createElement("strong");
            title.textContent = request.title || "İzin isteği";
            box.appendChild(title);
            const details = document.createElement("pre");
            details.textContent = request.details || "";
            box.appendChild(details);
            const approve = document.createElement("button");
            approve.textContent = "Onayla";
            approve.addEventListener("click", () => kararVer(request.request_key, "onayla"));
            box.appendChild(approve);
            const reject = document.createElement("button");
            reject.textContent = "Reddet";
            reject.addEventListener("click", () => kararVer(request.request_key, "reddet"));
            box.appendChild(reject);
            card.appendChild(box);
        }
        if (data.sonuc) sonucYaz(data.sonuc);
        if (data.warning) durumYaz(data.warning);
    } catch (error) {
        durumYaz("Bağlantı koptu; açık izin isteği reddedilecek.");
    }
}
setInterval(olaylariYukle, 500);
olaylariYukle();
window.addEventListener("beforeunload", () => {
    fetch("/cancel", {method: "POST", keepalive: true});
});
</script>
</body>
</html>
"""


def render_index(durum: str = "") -> str:
    return WEB_INDEX.replace("__STATUS__", html.escape(durum, quote=True))


VERI_YOK = "veri yok"


def _json_oku(yol: Path) -> dict[str, Any] | None:
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return veri if isinstance(veri, dict) else None


def _sonuc_klasoru(kok: Path) -> Path | None:
    """Koşunun çıktılarını barındıran en yeni runs/<oturum> klasörünü bulur."""
    try:
        adaylar = [d for d in (kok / "runs").iterdir() if d.is_dir()]
    except OSError:
        return None
    if not adaylar:
        return None
    adaylar.sort(key=lambda d: (d.stat().st_mtime, d.name))
    return adaylar[-1]


def sonuc_oku(kok: Path) -> dict[str, Any]:
    """Sonuç bölümlerini yalnızca koşunun ürettiği gerçek dosyalardan okur.

    Dosya eksik veya bozuksa ilgili bölüm "veri yok" döner; sahte değer üretilmez.
    """
    sonuc: dict[str, Any] = {"ajan1": VERI_YOK, "ajan2": VERI_YOK, "ajan3": VERI_YOK}
    klasor = _sonuc_klasoru(kok)
    if klasor is None:
        return sonuc

    a1 = _json_oku(klasor / "ajan1.json")
    if a1 is not None:
        icerik = a1.get("icerik") if isinstance(a1.get("icerik"), dict) else {}
        sonuc["ajan1"] = {
            "kurlar": icerik.get("kurlar") if isinstance(icerik.get("kurlar"), list) else [],
            "emtialar": icerik.get("emtialar") if isinstance(icerik.get("emtialar"), list) else [],
            "limanlar": icerik.get("liman_duyurulari") if isinstance(icerik.get("liman_duyurulari"), list) else [],
            "zaman": a1.get("zaman") or "",
        }

    a2 = _json_oku(klasor / "ajan2.json")
    if a2 is not None:
        icerik = a2.get("icerik") if isinstance(a2.get("icerik"), dict) else {}
        ozet = icerik.get("ozet") if isinstance(icerik.get("ozet"), dict) else {}
        baz = ozet.get("toplam_baz_maliyet_tl")
        uyar = ozet.get("toplam_uyarlanmis_maliyet_tl")
        sayilar: dict[str, int] = {}
        plan = icerik.get("tedarik_plani") if isinstance(icerik.get("tedarik_plani"), list) else []
        for satir in plan:
            if isinstance(satir, dict):
                ad = str(satir.get("onerilen_tedarikci") or "Bilinmiyor")
                sayilar[ad] = sayilar.get(ad, 0) + 1
        sonuc["ajan2"] = {
            "toplam_baz_maliyet_tl": baz,
            "toplam_uyarlanmis_maliyet_tl": uyar,
            "fark_tl": uyar - baz if isinstance(baz, (int, float)) and isinstance(uyar, (int, float)) else None,
            "doviz_maruziyet_orani": ozet.get("doviz_maruziyet_orani"),
            "tedarikci_sayilari": sayilar,
        }

    a3 = _json_oku(klasor / "ajan3.json")
    rapor = ""
    for ad in ("ajan3_raporu.md", "ajan3_onay_raporu.md"):
        try:
            rapor = (klasor / ad).read_text(encoding="utf-8")
            break
        except OSError:
            continue
    if a3 is not None or rapor:
        icerik = a3.get("icerik") if a3 and isinstance(a3.get("icerik"), dict) else {}
        ham_uyarilar = icerik.get("uyarilar")
        sonuc["ajan3"] = {
            "durum": a3.get("durum") if a3 else None,
            "gerekce": a3.get("gerekce") if a3 else None,
            "sorunlu_alanlar": a3.get("sorunlu_alanlar") if a3 else None,
            "rapor": rapor or None,
            "risk_durumu": icerik.get("risk_durumu"),
            "uyarilar": ham_uyarilar if isinstance(ham_uyarilar, list) else [],
        }
    return sonuc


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
        self.ipc_path: Path | None = None
        self.events: list[dict[str, Any]] = []
        self.pending_permissions: dict[str, dict[str, Any]] = {}
        self.status_by_agent: dict[str, str] = {}
        self.last_error = ""
        self._event_keys: set[str] = set()
        self._event_lock = threading.Lock()

    def _varsayilan_komut(self, csv_path: Path | None, fiyat: float, emtia: float) -> list[str]:
        gorev = (
            f"Sipariş CSV: {csv_path if csv_path else 'yok'}; "
            f"sipariş fiyat eşiği: {fiyat}%; emtia hareket eşiği: {emtia}%"
        )
        komut = [self.python_executable, str(self.kok / "src" / "cekirdek.py"), "--is", gorev]
        if self.ipc_path is not None:
            komut.extend(["--web-ipc-dir", str(self.ipc_path)])
        return komut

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

    def _ipc_sifirla(self) -> None:
        """Önceki koşunun IPC durum/karar dosyalarını siler.

        Yalnızca GUI'nin kendi temp IPC dizinindeki dosyalara dokunur;
        runs/ ve logs/ klasörlerine girilmez.
        """
        if self.ipc_path is None:
            return
        for desen in ("event-*.json", "decision-*.json", "shutdown.json"):
            for dosya in self.ipc_path.glob(desen):
                try:
                    dosya.unlink()
                except OSError:
                    pass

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
            self._ipc_sifirla()
            self.ipc_path = self.temp_path / f"run-{uuid.uuid4().hex}"
            self.ipc_path.mkdir(parents=True, exist_ok=False)
            with self._event_lock:
                self.events = []
                self.pending_permissions = {}
                self.status_by_agent = {}
                self.last_error = ""
                self._event_keys = set()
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

    def _reject_pending(self) -> None:
        if self.ipc_path is None:
            return
        with self._event_lock:
            events = list(self.pending_permissions.values())
            self.pending_permissions.clear()
        for event in events:
            key = event.get("request_key")
            if not isinstance(key, str):
                continue
            try:
                write_ipc_decision(self.ipc_path, key, "reddet", request_id=event.get("request_id"))
            except OSError:
                pass
        try:
            _ipc_write(self.ipc_path / "shutdown.json", {"shutdown": True})
        except OSError:
            pass

    def refresh_events(self) -> None:
        if self.ipc_path is None:
            return
        with self._event_lock:
            for file in sorted(self.ipc_path.glob("event-*.json")):
                if file.name in self._event_keys:
                    continue
                self._event_keys.add(file.name)
                try:
                    event = json.loads(file.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    self.last_error = "Olay akışı okunamadı"
                    continue
                if not isinstance(event, dict):
                    continue
                self.events.append(event)
                event_type = event.get("type")
                if event_type == "status" and event.get("agent") and event.get("status"):
                    self.status_by_agent[str(event["agent"])] = str(event["status"])
                elif event_type == "permission":
                    key = event.get("request_key")
                    if isinstance(key, str):
                        self.pending_permissions[key] = event
                elif event_type == "permission_result":
                    key = event.get("request_key")
                    if isinstance(key, str):
                        self.pending_permissions.pop(key, None)
        has_pending = bool(self.pending_permissions)
        if has_pending and self.process is not None and self.process.poll() is not None:
            self._reject_pending()
            self.last_error = "Süreç kapandı; açık izin isteği reddedildi."

    def snapshot(self) -> dict[str, Any]:
        self.refresh_events()
        with self._event_lock:
            return {
                "status": {"ajan1": "Bekliyor", "ajan2": "Bekliyor", "ajan3": "Bekliyor", **self.status_by_agent},
                "permissions": list(self.pending_permissions.values()),
                "warning": self.last_error,
                "sonuc": sonuc_oku(self.kok),
            }

    def decide(self, request_key: str, decision: str) -> bool:
        if decision not in ("onayla", "reddet"):
            raise ValueError("geçersiz karar")
        with self._event_lock:
            event = self.pending_permissions.get(request_key)
            if event is None:
                return False
        if self.ipc_path is None:
            return False
        write_ipc_decision(self.ipc_path, request_key, decision, request_id=event.get("request_id"))
        with self._event_lock:
            self.pending_permissions.pop(request_key, None)
        return True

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
            self._reject_pending()
            if process is not None and process.poll() is None:
                self._terminate_tree(process)
            self.process = None
            if process is not None:
                self.last_error = "İptal edildi; açık izin istekleri reddedildi."
            return process is not None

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
            elif yol == "/events":
                self._json(200, app.snapshot())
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
                elif yol.startswith("/permission/"):
                    parts = yol.strip("/").split("/")
                    if len(parts) != 3:
                        self._json(404, {"error": "bulunamadı"})
                        return
                    changed = app.decide(parts[1], parts[2])
                    self._json(200 if changed else 404, {"status": "recorded" if changed else "not_found"})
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
