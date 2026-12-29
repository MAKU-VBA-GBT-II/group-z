# Veri Kaynakları Notları (`ajan1.json`)

Bu dosyada `ajan1.json` çıktısındaki verileri nereden çektiğimi ve alanların ne anlama geldiğini kısaca not ettim.

## 1. TCMB (`https://www.tcmb.gov.tr/kurlar/today.xml`)

* **Hangi para birimleri:** Sadece `USD` ve `EUR` kurlarını alıyorum.

* **`alis` ve `satis` farkı:** `alis` bankanın dövizi bizden aldığı fiyat, `satis` ise bize sattığı fiyat. Aradaki fark normal alım-satım makası.

* **`tarih` ile `uretim_zamani` neden farklı?** `tarih` (`2026-12-21`) TCMB'nin kuru yayınladığı gün, `uretim_zamani` (`2026-12-22T00:19:37+03:00`) ise benim kodu çalıştırdığım saat. Kodu gece 00:19'da çalıştırdığım için sitede hâlâ bir gün öncenin kuru duruyordu.

* **Bugünkü değerler:**

  * USD: Alış `51.3481` TL, Satış `51.4406` TL (fark: `0.0925` TL)

  * EUR: Alış `54.901` TL, Satış `54.9999` TL (fark: `0.0989` TL)

## 2. Trading Economics (`https://tradingeconomics.com/commodities`)

Buradan 5 tane emtia çekiyorum:

* **Alüminyum (`Aluminum`):** `2715.75 USD/T` (değişim: `%-1.04`)

* **Bakır (`Copper`):** `5.4249 USD/Lbs` (değişim: `%0.78`)

* **Çelik (`Steel`):** `2906.0 CNY/T` (değişim: `%-0.31`)

* **Plastik / Polietilen (`Naphtha`):** `732.58 USD/T` (değişim: `%0.15`)

* **Ham Petrol / Nafta (`Crude Oil`):** `81.742 USD/Bbl` (değişim: `%1.3`)

Birimlerin karşılıkları:

* `USD/T`: Dolar / Ton

* `USD/Lbs`: Dolar / Pound (libre)

* `CNY/T`: Çin Yuanı / Ton

* `USD/Bbl`: Dolar / Varil

* **Çelik neden `CNY/T`?** Sitede çelik fiyatı dolar yerine yuan (`CNY`) cinsinden veriliyor. (JSON’da fiyat `birim_fiyat` alanında, para birimi ve ölçü ise `birim` alanında durur.)

* **Plastik / Polietilen satırında neden `Naphtha` geliyor?** Kodda (`ajan1_topla.py`) bu satır için sırayla `polyethylene`, `polypropylene`, `pvc`, `naphtha` aranıyor. Tabloda ilk üçü olmadığı için dördüncü sıradaki `Naphtha` (plastiğin hammaddesi) eşleşip geliyor.

* **`gunluk_degisim_yuzde`:** Bir önceki güne göre fiyatın yüzde kaç arttığını ya da düştüğünü gösteriyor.

## 3. T.C. Denizcilik GM (`https://denizcilik.uab.gov.tr/duyurular`)

Duyurular sayfasını tarayıp 5 limanı kontrol ediyorum:

1. Ambarlı Limanı (İstanbul) — arananlar: `ambarlı`, `ambarli`, `istanbul`

2. Alsancak Limanı (İzmir) — arananlar: `alsancak`, `izmir`

3. Mersin Uluslararası Limanı — arananlar: `mersin`

4. Samsunport Limanı — arananlar: `samsun`, `samsunport`

5. Derince Aktarma / Kocaeli — arananlar: `derince`, `kocaeli`, `izmit`

**Normal (1.0) / Aksama (1.65) nasıl belirleniyor?**
Kodda (`AKSAMA_ANAHTAR_KELIMELER`) şu kelimeler aranıyor:
`fırtına`, `firtina`, `kapalı`, `kapali`, `kısıt`, `kisit`, `grev`, `aksama`, `durdurul`, `olumsuz hava`, `uyarı`, `uyari`

Bir duyuru metninde hem limanın kendi kelimesi hem de bu kelimelerden en az biri aynı anda geçerse durum `"Aksama"` (`1.65`) oluyor ve o duyurunun başlığı alınıyor. Hiç eşleşme yoksa `"Normal"` (`1.0`) yazılıyor. Bu çalıştırmada 5 limanda da aksama duyurusu çıkmadığı için hepsi `"Normal"` geldi.
