#!/usr/bin/env python3
"""Grup Z Arayüz: etkileşimli terminal bileşenleri (İnşa Haftası 2).

Dört bileşen burada yoğunlaşır:
(a) iş girişi ve araç seçimi, (b) canlı ilerleme satırı, (c) izin onay ekranı
(izin kararı src/cekirdek.py içinde verilir), (d) sonuç ekranı.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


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
