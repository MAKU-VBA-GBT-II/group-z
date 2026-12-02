"""Ajan 1 — alma aşaması.

Tedarik sipariş verisini (data/tedarik_siparisleri.csv) okur ve
docs/mesaj-bicimi.md şemasına uygun bir mesaj JSON'u üretir.
Mesaj Ajan 2'ye (işleme) gider.

Kullanım (repo kök dizininden):
    python src/ajan1.py
    python src/ajan1.py --girdi data/tedarik_siparisleri.csv \
                        --cikti data/ajan1-cikti.json --mesaj-id m-0001
    python src/ajan1.py --red data/ornek-ajan2.json   # Ajan 2'nin red zarfını oku

Yalnızca Python standart kütüphanesi kullanır.
"""
import argparse
import csv
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

TR = timezone(timedelta(hours=3))

# CSV'deki sayısal alanlar ve tipleri (be-veri şemasına göre)
SAYISAL = {
    "miktar": int,
    "birim_fiyat_tl": float,
    "toplam_tutar_tl": float,
    "teslim_suresi_gun": int,
}

# data/ornek-ajan1.json kayıt biçimi: CSV alanı -> mesajdaki alan adı
ESLEME = {
    "siparis_id": "siparis_id",
    "tedarikci": "tedarikci",
    "urun_kategorisi": "urun",
    "miktar": "miktar",
    "teslim_suresi_gun": "teslim_gun",
}

MESAJ_ALANLARI = ("mesaj_id", "gonderen", "alici", "asama", "zaman",
                  "kaynak", "icerik", "durum")
RED_ALANLARI = ("mesaj_id", "gonderen", "alici", "durum",
                "gerekce", "kanit", "zaman")


def simdi():
    """ISO 8601, +03:00 saat dilimli zaman damgası."""
    return datetime.now(TR).replace(microsecond=0).isoformat()


def csv_oku(yol, tum_alanlar=False):
    """CSV'yi okur ve kayıtları ornek-ajan1.json biçimine getirir.

    Varsayılan: yalnızca ESLEME'deki 5 alan, örnekteki adlarla.
    tum_alanlar=True: CSV'deki tüm alanlar, özgün adlarıyla kalır.
    Sayısal alanlar dönüştürülür, diğerleri metin kalır.
    """
    with open(yol, encoding="utf-8-sig", newline="") as f:
        satirlar = list(csv.DictReader(f))
    kayitlar = []
    for no, satir in enumerate(satirlar, start=2):  # 1. satır başlık
        kayit = dict(satir)
        for alan, tip in SAYISAL.items():
            ham = kayit.get(alan, "")
            try:
                kayit[alan] = tip(ham)
            except (TypeError, ValueError):
                # Dönüştürülemeyeni olduğu gibi bırak; doğrulamayı Ajan 2 yapar.
                kayit[alan] = ham
        if not tum_alanlar:
            eksik = [a for a in ESLEME if a not in kayit]
            if eksik:
                raise ValueError(f"CSV'de eksik alan: {', '.join(eksik)}")
            kayit = {yeni: kayit[eski] for eski, yeni in ESLEME.items()}
        kayitlar.append(kayit)
    return kayitlar


def mesaj_uret(kayitlar, kaynak, mesaj_id="m-0001"):
    return {
        "mesaj_id": mesaj_id,
        "gonderen": "ajan1",
        "alici": "ajan2",
        "asama": "alma",
        "zaman": simdi(),
        "kaynak": str(kaynak),
        "icerik": {"kayitlar": kayitlar},
        "durum": "kabul",
    }


def mesaj_dogrula(mesaj):
    """Mesajı şemaya göre kontrol eder; hata listesi döndürür (boşsa geçerli)."""
    hatalar = [f"eksik alan: {a}" for a in MESAJ_ALANLARI if a not in mesaj]
    if hatalar:
        return hatalar
    if mesaj["gonderen"] not in ("ajan1", "ajan2", "ajan3"):
        hatalar.append("gonderen ajan1/ajan2/ajan3 olmalı")
    if mesaj["asama"] not in ("alma", "isleme", "teslim"):
        hatalar.append("asama alma/isleme/teslim olmalı")
    if mesaj["durum"] not in ("kabul", "red"):
        hatalar.append("durum kabul/red olmalı")
    try:
        datetime.fromisoformat(mesaj["zaman"])
    except ValueError:
        hatalar.append("zaman ISO 8601 değil")
    if not isinstance(mesaj["icerik"], dict):
        hatalar.append("icerik nesne olmalı")
    return hatalar


def red_incele(yol):
    """Ajan 2'nin gönderdiği dosyadan red zarfını bulur ve özetler.

    Dosya ya doğrudan bir red zarfıdır ya da `geri_gonderme` alanında taşır
    (data/ornek-ajan2.json böyle).
    """
    with open(yol, encoding="utf-8") as f:
        veri = json.load(f)
    zarf = veri.get("geri_gonderme", veri)
    eksik = [a for a in RED_ALANLARI if a not in zarf]
    if eksik:
        raise ValueError(f"red zarfında eksik alan: {', '.join(eksik)}")
    if zarf["durum"] != "red":
        raise ValueError("zarfın durumu 'red' değil")
    if not str(zarf["gerekce"]).strip():
        raise ValueError("gerekçesiz red geçersizdir")
    kanit = zarf["kanit"]
    return (
        f"{zarf['mesaj_id']} reddedildi ({zarf['gonderen']} → {zarf['alici']})\n"
        f"  gerekçe : {zarf['gerekce']}\n"
        f"  kanıt   : alan={kanit.get('alan')}, "
        f"beklenen={kanit.get('beklenen')}, gelen={kanit.get('gelen')}"
    )


def main():
    ap = argparse.ArgumentParser(description="Ajan 1 — alma aşaması")
    ap.add_argument("--girdi", default="data/tedarik_siparisleri.csv")
    ap.add_argument("--cikti", default="data/ajan1-cikti.json")
    ap.add_argument("--mesaj-id", default="m-0001")
    ap.add_argument("--tum-alanlar", action="store_true",
                    help="Örnekteki 5 alanın yerine CSV'nin tüm alanlarını yaz")
    ap.add_argument("--red", help="Ajan 2'den gelen red zarfı (JSON) dosyası")
    args = ap.parse_args()

    if args.red:
        try:
            print(red_incele(args.red))
        except (OSError, ValueError, json.JSONDecodeError) as e:
            sys.exit(f"HATA: {e}")
        return

    girdi = Path(args.girdi)
    if not girdi.exists():
        sys.exit(f"HATA: girdi bulunamadı: {girdi} "
                 "(önce `python src/veri_uret.py` çalıştır)")

    try:
        kayitlar = csv_oku(girdi, args.tum_alanlar)
    except ValueError as e:
        sys.exit(f"HATA: {e}")
    if not kayitlar:
        sys.exit("HATA: girdi dosyasında kayıt yok")

    mesaj = mesaj_uret(kayitlar, girdi.as_posix(), args.mesaj_id)
    hatalar = mesaj_dogrula(mesaj)
    if hatalar:
        sys.exit("HATA: mesaj şemaya uymuyor: " + "; ".join(hatalar))

    cikti = Path(args.cikti)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    with open(cikti, "w", encoding="utf-8") as f:
        json.dump(mesaj, f, ensure_ascii=False, indent=2)
    print(f"Tamam: {len(kayitlar)} kayıt → {cikti} "
          f"({mesaj['gonderen']} → {mesaj['alici']}, aşama: {mesaj['asama']})")


if __name__ == "__main__":
    main()
