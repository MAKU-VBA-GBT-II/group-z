#!/usr/bin/env python3
"""Çapraz-OS tek komutlu başlatıcı (yalnızca Python standart kütüphanesi).

İlk çalıştırmada repo içine izole sanal ortam (.venv) kurar, requirements.txt
bağımlılıklarını ve gerekiyorsa Playwright Chromium tarayıcısını yükler;
sonraki çalıştırmalarda kurulumu atlayıp programı .venv Python'u ile başlatır.

Kullanım:
    python baslat.py                # kurulum (gerekliyse) + Web GUI (varsayılan)
    python baslat.py --web          # Web GUI'yi açıkça başlat
    python baslat.py "görev metni"  # eski Çekirdek CLI akışı
    python baslat.py --sadece-kur   # yalnızca kurulum ve ortam doğrulaması
    python baslat.py --setup-only   # --sadece-kur ile aynı
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import venv
from pathlib import Path

KOK = Path(__file__).resolve().parent
VENV_DIZIN = KOK / ".venv"
GEREKSINIMLER = KOK / "requirements.txt"
KURULUM_ISARETI = VENV_DIZIN / ".kurulum-tamam"

WINDOWS = os.name == "nt"
VENV_BIN_AD = "Scripts" if WINDOWS else "bin"


def venv_python() -> Path:
    """Sanal ortamın Python yorumlayıcısının yolunu döndürür."""
    ad = "python.exe" if WINDOWS else "python3"
    aday = VENV_DIZIN / VENV_BIN_AD / ad
    if aday.is_file():
        return aday
    if WINDOWS:
        return VENV_DIZIN / VENV_BIN_AD / "python.exe"
    return VENV_DIZIN / VENV_BIN_AD / "python"


def calistir(komut: list[str]) -> None:
    """Alt süreci çalıştırır; çıkış kodu 0 değilse programı durdurur."""
    sonuc = subprocess.run(komut, cwd=str(KOK))
    if sonuc.returncode != 0:
        sys.exit(sonuc.returncode)


def kurulum_gerekli() -> bool:
    return not KURULUM_ISARETI.is_file()


def ortam_kur() -> None:
    """İzole .venv oluşturur, bağımlılıkları ve tarayıcıyı kurar."""
    if not venv_python().is_file():
        print("[BASLAT] Sanal ortam yok, .venv oluşturuluyor ...")
        venv.create(VENV_DIZIN, with_pip=True)

    py = str(venv_python())
    if kurulum_gerekli():
        if not GEREKSINIMLER.is_file():
            sys.exit(f"[BASLAT] Hata: {GEREKSINIMLER} bulunamadı.")
        print("[BASLAT] Bağımlılıklar kuruluyor (requirements.txt) ...")
        calistir([py, "-m", "pip", "install", "--upgrade", "pip"])
        calistir([py, "-m", "pip", "install", "-r", str(GEREKSINIMLER)])
        print("[BASLAT] Playwright Chromium tarayıcısı kuruluyor ...")
        calistir([py, "-m", "playwright", "install", "chromium"])
        KURULUM_ISARETI.write_text("ok\n", encoding="utf-8")
        print("[BASLAT] Kurulum tamamlandı.")
    else:
        print("[BASLAT] Kurulum zaten yapılmış, atlanıyor.")


def dogrula() -> None:
    """Kurulumun doğrulaması: .venv Python'u ile üçüncü parti paketleri içe aktarır."""
    py = str(venv_python())
    kontrol = "import requests, bs4, pandas, matplotlib, playwright"
    sonuc = subprocess.run([py, "-c", kontrol], cwd=str(KOK))
    if sonuc.returncode != 0:
        sys.exit("[BASLAT] Hata: doğrulama başarısız, bağımlılıklar eksik.")
    print("[BASLAT] Doğrulama başarılı: .venv ve tüm bağımlılıklar hazır.")


def main() -> None:
    # Windows konsolları (cp1252/cp1254) Türkçe karakterleri basamayabilir;
    # çıktıyı UTF-8'e zorla, basılamayan karakteri değiştirerek at.
    for akis in (sys.stdout, sys.stderr):
        if hasattr(akis, "reconfigure"):
            akis.reconfigure(encoding="utf-8", errors="replace")

    ayrastirici = argparse.ArgumentParser(description="Grup Z çok ajanlı program başlatıcısı")
    ayrastirici.add_argument(
        "--sadece-kur", "--setup-only", dest="sadece_kur", action="store_true",
        help="Arayüzü açmadan yalnızca kurulum ve ortam doğrulaması yapar",
    )
    ayrastirici.add_argument(
        "--web", action="store_true", help="Web GUI'yi açıkça başlat",
    )
    ayrastirici.add_argument(
        "--port", type=int, default=8765, help="Web GUI portu (varsayılan: 8765)",
    )
    ayrastirici.add_argument(
        "--no-browser", action="store_true", help="Tarayıcıyı otomatik açma",
    )
    ayrastirici.add_argument(
        "istek", nargs="*", help="Çekirdek'e iletilecek isteğe bağlı görev metni",
    )
    args = ayrastirici.parse_args()

    ortam_kur()
    dogrula()
    if args.sadece_kur:
        print("[BASLAT] --sadece-kur: kurulum doğrulandı, program başlatılmıyor.")
        return

    if args.web or not args.istek:
        sys.path.insert(0, str(KOK / "src"))
        from arayuz import serve_web

        serve_web(
            kok=KOK,
            python_executable=str(venv_python()),
            port=args.port,
            open_browser=not args.no_browser,
        )
        return

    cekirdek = KOK / "src" / "cekirdek.py"
    if not cekirdek.is_file():
        sys.exit(f"[BASLAT] Hata: {cekirdek} bulunamadı.")
    komut = [str(venv_python()), str(cekirdek)]
    if args.istek:
        komut.append(" ".join(args.istek))
    sys.exit(subprocess.run(komut, cwd=str(KOK)).returncode)


if __name__ == "__main__":
    main()
