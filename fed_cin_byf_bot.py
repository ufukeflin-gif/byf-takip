import os, json, requests
import yfinance as yf

TOKEN = os.getenv("TELEGRAM_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
CHAT = os.getenv("TELEGRAM_CHAT_ID") or os.getenv("CHAT_ID")
FRED = os.getenv("FRED_API_KEY") or os.getenv("FRED_KEY")

DEFTER = [
    {"ad": "GMSTR", "kod": "GMSTR.IS", "maliyet": 410.0, "hedef": 445.0},
    {"ad": "GLDTR", "kod": "GLDTR.IS", "maliyet": 499.90, "hedef": 520.0},
]

def telegram(mesaj):
    if not TOKEN or not CHAT:
        print("Telegram bilgisi yok, mesaj sadece burada:")
        print(mesaj)
        return
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            data={"chat_id": CHAT, "text": mesaj},
            timeout=30,
        )
        print("Telegram cevap:", r.status_code)
    except Exception as e:
        print("Telegram hatasi:", e)

def fed():
    if not FRED:
        return None, None
    try:
        r = requests.get(
            "https://api.stlouisfed.org/fred/series/observations",
            params={"series_id": "DFF", "api_key": FRED, "file_type": "json",
                    "sort_order": "desc", "limit": 5},
            timeout=30,
        ).json()
        for o in r.get("observations", []):
            if o.get("value") not in (None, "."):
                return float(o["value"]), o.get("date", "")
    except Exception as e:
        print("Fed hatasi:", e)
    return None, None

def cin():
    try:
        with open("makro_cin.json", encoding="utf-8") as f:
            d = json.load(f)
        return float(d["cin_pmi"]), float(d["onceki_pmi"])
    except Exception:
        return 49.5, 49.4

def analiz(d):
    ad = d["ad"]
    kod = d["kod"]
    maliyet = d["maliyet"]
    hedef = d["hedef"]
    try:
        veri = yf.Ticker(kod).history(period="1y", interval="1d", auto_adjust=False)
        if veri is None or veri.empty:
            return f"{ad}: veri gelmedi"
        kapanis = veri["Close"]
        if hasattr(kapanis, "columns"):
            kapanis = kapanis.iloc[:, 0]
        kapanis = kapanis.squeeze().dropna().astype(float)
        if len(kapanis) < 55:
            return f"{ad}: veri az ({len(kapanis)} gun)"

        fiyat = float(kapanis.iloc[-1])
        ema20_seri = kapanis.ewm(span=20, adjust=False).mean()
        ema50_seri = kapanis.ewm(span=50, adjust=False).mean()
        ema20 = float(ema20_seri.iloc[-1])
        ema50 = float(ema50_seri.iloc[-1])

        fark = kapanis.diff()
        kazanc = fark.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
        kayip = (-fark.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
        son_kazanc = float(kazanc.iloc[-1])
        son_kayip = float(kayip.iloc[-1])
        rsi = 100.0 if son_kayip == 0 else 100 - (100 / (1 + son_kazanc / son_kayip))

        kar = (fiyat / maliyet - 1) * 100
        hedefe = (hedef / fiyat - 1) * 100
        zarar_seviye = maliyet * 0.95
        iki_gun_ema50_alti = (
            float(kapanis.iloc[-1]) < float(ema50_seri.iloc[-1])
            and float(kapanis.iloc[-2]) < float(ema50_seri.iloc[-2])
        )
        zarar_kes = fiyat < zarar_seviye and iki_gun_ema50_alti

        if rsi >= 70:
            rsi_yorum = "şişmiş ⚠️"
        elif rsi >= 60:
            rsi_yorum = "güçlü ama dikkat"
        elif rsi <= 30:
            rsi_yorum = "ucuz / aşırı satım 🟢"
        elif rsi <= 40:
            rsi_yorum = "ucuzlamaya yakın"
        else:
            rsi_yorum = "normal"

        if fiyat >= hedef:
            karar = "🔴 HEDEFE GELDİ: SAT / KÂR AL"
        elif zarar_kes:
            karar = "🔴 ZARAR KES: SAT"
        elif fiyat > ema20 and fiyat > ema50 and rsi >= 70:
            karar = "🟡 TUT AMA EKLEME: RSI şişmiş"
        elif fiyat > ema20 and fiyat > ema50:
            karar = "🟢 TUT: Günlük ve aylık trend yukarı"
        elif fiyat < ema20 and fiyat < ema50:
            karar = "🟠 ZAYIF: EKLEME, dikkatli ol"
        elif fiyat > ema50:
            karar = "🟡 BEKLE: Aylık trend yukarı, günlük düzeltme var"
        else:
            karar = "🟡 BEKLE: Günlük toparlanma var, aylık trend hâlâ aşağı"

        satirlar = [
            f"{ad}: {fiyat:.2f}",
            f"Defter: maliyet {maliyet:.2f} | kâr/zarar %{kar:+.1f}",
            f"Hedef: {hedef:.2f} (hedefe %{hedefe:+.1f}) | Zarar kes seviyesi: {zarar_seviye:.2f}",
            f"EMA20 (bugün): {ema20:.2f} - fiyat {'üstünde ✅' if fiyat > ema20 else 'altında ❌'}",
            f"EMA50 (aylık trend): {ema50:.2f} - fiyat {'üstünde ✅' if fiyat > ema50 else 'altında ❌'}",
            f"RSI: {rsi:.0f} - {rsi_yorum}",
            f"Karar: {karar}",
        ]
        if zarar_kes:
            satirlar.append("Sebep: Maliyetin %5 altındasın ve 2 gün EMA50 altında kapattı.")
        return "\n".join(satirlar)
    except Exception as e:
        return f"{ad}: veri alınamadı ({e})"

def main():
    faiz, tarih = fed()
    pmi, onceki = cin()
    mesaj = "📊 BYF ANALİST RAPORU\n\n"
    if faiz is not None:
        mesaj += f"🇺🇸 Fed faizi: %{faiz:.2f} ({tarih})\n"
    else:
        mesaj += "🇺🇸 Fed faizi: alınamadı\n"
    mesaj += f"🇨🇳 Çin PMI: {pmi} (önceki {onceki}) {'genişleme 🟢' if pmi >= 50 else 'daralma 🔴'}\n\n"
    for d in DEFTER:
        mesaj += analiz(d) + "\n\n"
    mesaj += "⚠️ Otomatik analizdir, yatırım tavsiyesi değildir."
    print(mesaj)
    telegram(mesaj)

if __name__ == "__main__":
    main()
