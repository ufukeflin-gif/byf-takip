# google_ads_elektrik_bot.py
# Elektrik ariza - Google Ads takip programi
# Durum: BASLADI, reklam yayinda

import os
import requests

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

TELEFON = "05393720277"
GUNLUK_BUTCE = 500
TIKLAMA_LIMITI_TL = 30
KAPATMA_LIMITI_TL = 100

BOLGELER = {
    "Çekmeköy": 150,
    "Ümraniye": 150,
    "Sancaktepe": 75,
    "Ataşehir": 75,
    "Beykoz": 25,
    "Şile": 25,
}

ANAHTAR_KELIMELER = [
    "elektrikçi ustası",
    "elektrik tamiri",
    "en yakın elektrikçi",
    "avize montajı",
    "priz tamiri",
    "elektrik pano tamiri",
    "ev elektrik arızası",
    "sigorta tamiri",
    "elektrikçi tamir",
    "sigorta kutusu arızası",
    "ev tipi şarj istasyonu kurulumu",
    "kaçak akım tamiri",
    "şartel attı",
]

YASAK_KELIMELER = [
    "iş ilanı", "eleman", "maaş", "fatura", "fatura öde",
    "elektrik kesintisi", "bedas", "ayedaş", "kurs", "eğitim",
]

IYI_KELIMELER = [
    "elektrik", "şartel", "priz", "sigorta",
    "kaçak akım", "avize", "pano", "şarj istasyonu",
]

def kelimeyi_degerlendir(harcanan_tl, arama_sayisi, tiklama_tl=0):
    if tiklama_tl > TIKLAMA_LIMITI_TL:
        return "PAHALI - KAPAT"
    if harcanan_tl >= KAPATMA_LIMITI_TL and arama_sayisi == 0:
        return "KAPAT"
    if arama_sayisi >= 2:
        return "BUTCE_ARTIR"
    return "BEKLE"

def yeni_kelime_mi(arama_metni):
    metin = arama_metni.lower()
    for yasak in YASAK_KELIMELER:
        if yasak in metin:
            return False
    return any(iyi in metin for iyi in IYI_KELIMELER)

def telegram_gonder(mesaj):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram ayari yok, mesaj gonderilmedi")
        print(mesaj)
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": TELEGRAM_CHAT_ID, "text": mesaj})

def rapor_olustur():
    satirlar = [
        "GOOGLE ADS ELEKTRIK RAPORU",
        f"Telefon: {TELEFON}",
        f"Gunluk butce: {GUNLUK_BUTCE} TL",
        f"Tiklama limiti: {TIKLAMA_LIMITI_TL} TL",
        "",
        "BOLGELER:",
    ]
    for bolge, butce in BOLGELER.items():
        satirlar.append(f"- {bolge}: {butce} TL")
    satirlar.append("")
    satirlar.append(f"ANAHTAR KELIMELER: {len(ANAHTAR_KELIMELER)} tane")
    for k in ANAHTAR_KELIMELER:
        satirlar.append(f'- "{k}"')
    satirlar.append("")
    satirlar.append("Kural: 100 TL harcayip 0 arama getiren kelime kapanir.")
    satirlar.append("Kural: Tiklama 30 TL ustu olursa uyar.")
    satirlar.append("Durum: BASLADI, reklam yayinda")
    return "\n".join(satirlar)

if __name__ == "__main__":
    rapor = rapor_olustur()
    print(rapor)
    telegram_gonder(rapor)