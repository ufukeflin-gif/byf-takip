import os, requests, io, json
import pandas as pd
import yfinance as yf

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

DEFTER = {
    "GMSTR": {"kod": "GMSTR.IS", "maliyet": 410.00, "hedef": 445.00},
    "GLDTR": {"kod": "GLDTR.IS", "maliyet": 499.90, "hedef": 520.00},
}

def telegram_gonder(m):
    requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                  data={"chat_id": CHAT_ID, "text": m}, timeout=15)

def fed_faizi():
    for url in [
        "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFF",
        "https://fred.stlouisfed.org/data/DFF.txt",
    ]:
        try:
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
            if r.status_code != 200:
                continue
            if url.endswith(".csv?id=DFF"):
                df = pd.read_csv(io.StringIO(r.text)).dropna()
                return float(df.iloc[-1, 1])
            else:
                satirlar = [s.split() for s in r.text.splitlines() if s[:4].isdigit()]
                return float(satirlar[-1][1])
        except Exception:
            pass
    return None

def cin_pmi():
    try:
        with open("makro_cin.json", encoding="utf-8") as f:
            d = json.load(f)
        # isimler ne olursa olsun sayıları al
        sayilar = [v for v in d.values() if isinstance(v, (int, float))]
        if len(sayilar) >= 2:
            return sayilar[0], sayilar[1]
        if len(sayilar) == 1:
            return sayilar[0], None
    except Exception:
        pass
    return 50.3, 49.8

def veri_cek(ticker):
    # 1. yol
    df = yf.download(ticker, period="max", interval="1d",
                     progress=False, auto_adjust=True, multi_level_index=False)
    k = None
    if df is not None and not df.empty and "Close" in df:
        k = df["Close"]
        if isinstance(k, pd.DataFrame):
            k = k.iloc[:, 0]
        k = pd.to_numeric(k, errors="coerce").dropna()
    # 2. yol: az geldiyse Ticker ile tekrar dene
    if k is None or len(k) < 15:
        try:
            h = yf.Ticker(ticker).history(period="max", interval="1d", auto_adjust=True)
            if not h.empty:
                k2 = pd.to_numeric(h["Close"], errors="coerce").dropna()
                if k is None or len(k2) > len(k):
                    k = k2
        except Exception:
            pass
    return k

def analiz(ticker):
    k = veri_cek(ticker)
    if k is None or len(k) == 0:
        return None
    fiyat = float(k.iloc[-1])
    gun = len(k)

    def ema(span):
        span = min(span, gun)
        return float(k.ewm(span=span, adjust=False).mean().iloc[-1])

    ema10, ema20 = ema(10), ema(20)
    ema50 = ema(50) if gun >= 50 else ema10  # veri azsa ana trend = EMA10

    if gun >= 15:
        delta = k.diff()
        kazanc = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
        kayip = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
        rs = kazanc.iloc[-1] / kayip.iloc[-1] if kayip.iloc[-1] != 0 else 100
        rsi = float(100 - (100 / (1 + rs)))
    else:
        rsi = 50.0

    degisim10 = float((k.iloc[-1] / k.iloc[-min(11, gun)] - 1) * 100) if gun > 1 else 0
    return fiyat, ema10, ema20, ema50, rsi, gun, degisim10

fed = fed_faizi()
pmi, onceki = cin_pmi()

rapor = "📊 BYF ANALİST RAPORU\n\n"
rapor += f"🇺🇸 Fed faizi: {'%' + str(fed) if fed else 'alınamadı'}\n"
rapor += f"🇨🇳 Çin PMI: {pmi} (önceki {onceki}) {'genişleme 🟢' if pmi >= 50 else 'daralma 🔴'}\n\n"

for isim, d in DEFTER.items():
    try:
        s = analiz(d["kod"])
    except Exception as e:
        rapor += f"{isim}: hata ({e})\n\n"; continue
    if not s:
        rapor += f"{isim}: veri yok\n\n"; continue

    fiyat, ema10, ema20, ema50, rsi, gun, deg10 = s
    kar = (fiyat / d["maliyet"] - 1) * 100
    kalan = (d["hedef"] / fiyat - 1) * 100
    zarar_kes = d["maliyet"] * 0.95

    if fiyat <= zarar_kes:
        karar = "🔴 ZARAR KES: SAT"
    elif fiyat >= d["hedef"]:
        karar = "🔴 HEDEF GELDİ: SAT"
    elif fiyat > ema20 and ema10 > ema20 and rsi < 70:
        karar = "🟢 TUT: Trend yukarı" if kar > 0 else "🟢 KADEMELİ AL"
    elif fiyat > ema20 and rsi >= 70:
        karar = "🟠 TUT AMA EKLEME: RSI şişmiş"
    elif fiyat < ema10 and fiyat < ema20:
        karar = "🟡 BEKLE / ALMA: EMA altında"
    else:
        karar = "🟡 BEKLE: Yön net değil"

    rapor += f"{'🥈' if isim=='GMSTR' else '🥇'} {isim}: {fiyat:.2f} ({gun} gün veri)\n"
    rapor += f"Defter: Maliyet {d['maliyet']} | Kâr %{kar:+.2f} | Hedef {d['hedef']} (kalan %{kalan:.2f}) | Zarar kes {zarar_kes:.2f}\n"
    rapor += f"EMA10: {ema10:.2f} | EMA20: {ema20:.2f} | RSI: {rsi:.0f} | 10G: %{deg10:+.1f}\n"
    rapor += f"{karar}\n\n"

rapor += "⚠️ Otomatik analizdir, yatırım tavsiyesi değildir."
print(rapor)
telegram_gonder(rapor)