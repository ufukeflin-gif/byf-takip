## google_ads_elektrik_bot.py
# Elektrik ariza - Google Ads takip programi
# Ilk surum: BASLADI modu (para harcamaz)

import os
import requests

# ===== AYARLAR =====
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

TELEFON = "05393720277"
GUNLUK_BUTCE = 500

BOLGELER = {
    "Çekmeköy": 150,
    "Ümraniye": 150,
    "Sancaktepe": 75,
    "Ataşehir": 75,
    "Beykoz": 25,
    "Şile": 25,
}

# Bu kelimeler musteri degil, yasaklanacak
YASAK_KELIMELER = [
    "iş ilanı", "eleman", "maaş", "fatura", "fatura öde",
    "elektrik kesintisi", "bedaş", "ayedaş", "kurs", "eğitim",
]

# Kural: bu kadar para harcayip 0 arama getiren kelime kapanir
KAPATMA_LIMITI_TL = 100

def kelimeleri_uret():
    """Her bolge icin kelime listesi uretir."""
    sablonlar = [
        "{bolge} elektrikçi",
        "{bolge} elektrik arıza",
        "{bolge} acil elektrikçi",
        "{bolge} elektrik tamir",
    ]
    sonuc = []
    for bolge, butce in BOLGELER.items():
        for sablon in sablonlar:
            sonuc.append({
                "bolge": bolge,
                "kelime": sablon.format(bolge=bolge.lower()),
                "butce": butce,
            })
    return sonuc

def kelimeyi_degerlendir(kelime, harcanan_tl, arama_sayisi):
    """Kotu kelimeyi kapat, iyi kelimeyi buyut."""
    if harcanan_tl >= KAPATMA_LIMITI_TL and arama_sayisi == 0:
        return "KAPAT"
    if arama_sayisi >= 2:
        return "BUTCE_ARTIR"
    return "BEKLE"

def yeni_kelime_mi(arama_metni):
    """Insanlarin yazdigi yeni arama musteri mi?"""
    metin = arama_metni.lower()
    for yasak in YASAK_KELIMELER:
        if yasak in metin:
            return False
    return "elektrik" in metin

def telegram_gonder(mesaj):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram ayari yok, mesaj ekrana yazildi:")
        print(mesaj)
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": TELEGRAM_CHAT_ID, "text": mesaj}, timeout=20)

def rapor_olustur():
    kelimeler = kelimeleri_uret()
    satirlar = [
        "GOOGLE ADS ELEKTRIK RAPORU",
        f"Telefon: {TELEFON}",
        f"Gunluk butce: {GUNLUK_BUTCE} TL",
        "",
        "BOLGELER:",
    ]
    for bolge, butce in BOLGELER.items():
        satirlar.append(f"- {bolge}: {butce} TL")
    satirlar.append("")
    satirlar.append(f"Toplam kelime: {len(kelimeler)}")
    for k in kelimeler:
        satirlar.append(f"- {k['kelime']}")
    satirlar.append("")
    satirlar.append("Kural: 100 TL harcayip 0 arama getiren kelime kapanir.")
    satirlar.append(BASLADI Durum: # modu, henuz para harcanmiyor.")
    return "\n".join(satirlar)

if __name__ == "__main__":
    rapor = rapor_olustur()
    print(rapor)
    telegram_gonder(rapor)