#!/usr/bin/env python3
"""SAHTE Zed ACP ajanı — yalnızca tests/test_cekirdek.py için (gerçek koşu DEĞİL).

Stdio üzerinden minimal JSON-RPC 2.0 / ACP konuşur: initialize, session/new,
session/prompt'a yanıt verir. Prompt içindeki ANAHTAR: DEĞER satırlarını okur
(AJAN_ADIN, TUR, CIKTI_DOSYASI, SENARYO) ve senaryoya göre sözleşme uyumlu
kabul/red zarfını CIKTI_DOSYASI'na yazar.

Bu dosya ve ürettiği kayıtlar sahtedir; runs/ veya logs/ altına YAZMAZ.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone


def simdi_iso() -> str:
    return datetime.now(timezone(timedelta(hours=3))).isoformat(timespec="seconds")


def yanitla(mid, sonuc: dict) -> None:
    print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": sonuc}, ensure_ascii=False), flush=True)


def bildir(session_id: str, metin: str) -> None:
    print(
        json.dumps(
            {
                "jsonrpc": "2.0",
                "method": "session/update",
                "params": {
                    "sessionId": session_id,
                    "update": {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": metin}},
                },
            },
            ensure_ascii=False,
        ),
        flush=True,
    )


def kabul_zarfi(ajan: str, tur: int) -> dict:
    alici = {"ajan1": "ajan2", "ajan2": "ajan3", "ajan3": "kullanici"}[ajan]
    return {
        "mesaj_id": f"sahte-{ajan}-{tur}",
        "gonderen": ajan,
        "alici": alici,
        "asama": "alma" if ajan == "ajan1" else ("isleme" if ajan == "ajan2" else "teslim"),
        "zaman": simdi_iso(),
        "kaynak": "tests/sahte_acp_ajani.py",
        "icerik": {"ozet": {"sahte": True, "ajan": ajan, "tur": tur}, "satirlar": []},
        "durum": "kabul",
    }


def red_zarfi(ajan: str, tur: int) -> dict:
    hedef = {"ajan2": "ajan1", "ajan3": "ajan2"}[ajan]
    return {
        "mesaj_id": f"red-sahte-{ajan}-{tur}",
        "gonderen": ajan,
        "alici": hedef,
        "durum": "red",
        "hedef_ajan": hedef,
        "gerekce": f"sahte red gerekçesi (ajan={ajan}, tur={tur}): icerik.kurlar listesi boş",
        "sorunlu_alanlar": [{"alan": "icerik.kurlar", "beklenen": "en az 1 öğeli liste", "gelen": None}],
        "zaman": simdi_iso(),
    }


def isle(prompt_metni: str) -> dict:
    alanlar: dict[str, str] = {}
    for satir in prompt_metni.splitlines():
        if ": " in satir and satir.split(": ")[0].isupper():
            anahtar, deger = satir.split(": ", 1)
            alanlar[anahtar] = deger
    ajan = alanlar.get("AJAN_ADIN", "ajan1")
    tur = int(alanlar.get("TUR", "1"))
    cikti_yolu = alanlar.get("CIKTI_DOSYASI", "")
    senaryo = alanlar.get("SENARYO", "HEP_KABUL")

    zarf = kabul_zarfi(ajan, tur)
    if senaryo == "AJAN2_1_RED" and ajan == "ajan2" and tur == 1:
        zarf = red_zarfi(ajan, tur)
    elif senaryo == "SINIR_ASIMI" and ajan == "ajan2":
        zarf = red_zarfi(ajan, tur)
    elif senaryo == "ZARF_HATALI" and ajan == "ajan2":
        zarf = {"mesaj_id": "sahte-bozuk", "gonderen": ajan, "durum": "red"}  # hedef_ajan/gerekce eksik

    hedef = __import__("pathlib").Path(cikti_yolu)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_text(json.dumps(zarf, ensure_ascii=False, indent=2), encoding="utf-8")
    return zarf


def main() -> int:
    for satir in sys.stdin:
        satir = satir.strip()
        if not satir:
            continue
        try:
            mesaj = json.loads(satir)
        except json.JSONDecodeError:
            continue
        method = mesaj.get("method")
        mid = mesaj.get("id")
        if method == "initialize":
            yanitla(mid, {"protocolVersion": 1, "agentCapabilities": {}, "authMethods": []})
        elif method == "session/new":
            yanitla(mid, {"sessionId": "sahte-oturum"})
        elif method == "session/prompt":
            parcalar = mesaj.get("params", {}).get("prompt", [])
            metin = "".join(p.get("text", "") for p in parcalar if isinstance(p, dict))
            bildir("sahte-oturum", "sahte ajan çalışıyor")
            isle(metin)
            bildir("sahte-oturum", "sahte ajan çıktıyı yazdı")
            yanitla(mid, {"stopReason": "end_turn"})
        elif method == "session/request_permission":
            yanitla(mid, {"outcome": {"outcome": "cancelled"}})
        elif mid is not None:
            yanitla(mid, {})
    return 0


if __name__ == "__main__":
    sys.exit(main())
