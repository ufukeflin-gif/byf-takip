import os, requests, json
import pandas as pd
import yfinance as yf

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

DEFTER = {
    "GMSTR": {"kod": "GMSTR.IS", "emtia": "SI=F", "maliyet": 410.00, "hedef": 445.00},
    "GLDTR": {"kod": "GLDTR.IS", "emtia": "GC=F", "maliyet": 499.90, "hedef": 520.00},
}

def telegram_gonder(m):
    requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                  data={"chat_id": CHAT_ID, "text": m}, timeout=15)

def kapanis(ticker):
    df = yf.download(ticker, period="6mo", interval="1d",
                     progress=False, auto_adjust=True, multi_level_index=False)
    if df is None or df.empty:
        return None
    k = df["Close"]
    if isinstance(k, pd.DataFrame):
        k = k.iloc[:, 0]
    return pd.to_numeric(k, errors="coerce").dropna()

def fed_faizi():
    try:
        k = kapanis("ZQ=F")  # Fed fon vadelisi: faiz = 100 - fiyat
        return round(float(100 - k.iloc[-1]), 2)
    except Exception:
        return None

def cin_pmi():
    try:
        with open("makro_cin.json", encoding="utf-8") as f:
            d = json.load(f)
        s = [v for v in d.values() if isinstance(v, (int, float))]
        if len(s) >= 2:
            return s[0], s[1]
    except Exception:
        pass
    return 50.3, 49.8

usdtry = kapanis("USDTRY=X")

def analiz(d):
    gercek = kapanis(d["kod"])
    fiyat = float(gercek.iloc[-1])  # defter fiyatı gerçek BYF fiyatı

    emtia = kapanis(d["emtia"])
    # emtia ($) x dolar/tl = TL trendi, sonra bugünkü BYF fiyatına ölçekle
    ortak = pd.concat([emtia, usdtry], axis=1, join="inner").dropna()
    trend = ortak.iloc[:, 0] * ortak.iloc[:, 1]
    k = trend / trend.iloc[-1] * fiyat  # son gün = gerçek fiyat

    ema10 = float(k.ewm(span=10, adjust=False).mean().iloc[-1])
    ema20 = float(k.ewm(span=20, adjust=False).mean().iloc[-1])
    ema50 = float(k.ewm(span=50, adjust=False).mean().iloc[-1])

    delta = k.diff()
    kazanc = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    kayip = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rs = kazanc.iloc[-1] / kayip.iloc[-1] if kayip.iloc[-1] != 0 else 100
    rsi = float(100 - (100 / (1 + rs)))
    deg10 = float((k.iloc[-1] / k.iloc[-11] - 1) * 100)
    return fiyat, ema10, ema20, ema50, rsi, deg10

fed = fed_faizi()
pmi, onceki = cin_pmi()

rapor = "📊 BYF ANALİST RAPORU\n\n"
rapor += f"🇺🇸 Fed faizi: {'%' + str(fed) if fed else 'alınamadı'}\n"
rapor += f"🇨🇳 Çin PMI: {pmi} (önceki {onceki}) {'genişleme 🟢' if pmi >= 50 else 'daralma 🔴'}\n\n"

for isim, d in DEFTER.items():
    try:
        fiyat, ema10, ema20, ema50, rsi, deg10 = analiz(d)
    except Exception as e:
        rapor += f"{isim}: hata ({e})\n\n"; continue

    kar = (fiyat / d["maliyet"] - 1) * 100
    kalan = (d["hedef"] / fiyat - 1) * 100
    zarar_kes = d["maliyet"] * 0.95

    if fiyat <= zarar_kes:
        karar = "🔴 ZARAR KES: SAT"
    elif fiyat >= d["hedef"]:
        karar = "🔴 HEDEF GELDİ: SAT"
    elif kalan <= 1.5 and rsi >= 65:
        karar = "🟠 HEDEFE YAKIN + RSI ŞİŞMİŞ: KADEMELİ SAT"
    elif fiyat > ema20 and ema20 > ema50 and rsi < 70:
        karar = "🟢 TUT: Trend yukarı" if kar > 0 else "🟢 KADEMELİ AL"
    elif fiyat > ema20 and rsi >= 70:
        karar = "🟠 TUT AMA EKLEME: RSI şişmiş"
    elif fiyat < ema20:
        karar = "🟡 BEKLE / ALMA: EMA20 altında"
    else:
        karar = "🟡 BEKLE: Yön net değil"

    rapor += f"{'🥈' if isim=='GMSTR' else '🥇'} {isim}: {fiyat:.2f}\n"
    rapor += f"Defter: Maliyet {d['maliyet']} | Kâr %{kar:+.2f} | Hedef {d['hedef']} (kalan %{kalan:.2f}) | Zarar kes {zarar_kes:.2f}\n"
    rapor += f"EMA10: {ema10:.2f} | EMA20: {ema20:.2f} | EMA50: {ema50:.2f}\n"
    rapor += f"RSI: {rsi:.0f} | 10G: %{deg10:+.1f}\n{karar}\n\n"

rapor += "⚠️ Otomatik analizdir, yatırım tavsiyesi değildir."
print(rapor)
telegram_gonder(rapor)