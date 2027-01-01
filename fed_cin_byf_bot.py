import os, requests
import pandas as pd
import yfinance as yf

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

SEMBOLLER = {
    "GMSTR": {"kod": "GMSTR.IS", "emtia": "SI=F", "ad": "Gümüş"},
    "GLDTR": {"kod": "GLDTR.IS", "emtia": "GC=F", "ad": "Altın"},
}

def telegram_gonder(m):
    requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        data={"chat_id": CHAT_ID, "text": m},
        timeout=15,
    )

def kapanis(ticker):
    try:
        df = yf.Ticker(ticker).history(period="6mo", interval="1d")
        if df is not None and not df.empty and "Close" in df:
            s = pd.to_numeric(df["Close"], errors="coerce").dropna()
            if len(s) > 15:
                return s
    except Exception as e:
        print(ticker, "hata1", e)
    try:
        df = yf.download(ticker, period="6mo", interval="1d",
                         auto_adjust=False, progress=False,
                         threads=False)
        if df is None or df.empty:
            return None
        s = df["Close"]
        if isinstance(s, pd.DataFrame):
            s = s.iloc[:, 0]
        return pd.to_numeric(s, errors="coerce").dropna()
    except Exception as e:
        print(ticker, "hata2", e)
        return None

def rsi(s, n=14):
    d = s.diff()
    kazanc = d.clip(lower=0).rolling(n).mean()
    kayip = (-d.clip(upper=0)).rolling(n).mean()
    kayip = kayip.replace(0, 0.000001)
    rs = kazanc / kayip
    deger = (100 - 100 / (1 + rs)).iloc[-1]
    if pd.isna(deger):
        return 50.0
    return float(deger)

def analiz(ad, bilgi):
    s = kapanis(bilgi["kod"])
    e = kapanis(bilgi["emtia"])
    if s is None or len(s) < 15:
        n = 0 if s is None else len(s)
        return f"{ad}: Veri yok (satır {n})"

    fiyat = float(s.iloc[-1])
    onceki = float(s.iloc[-2])
    gunluk = (fiyat / onceki - 1) * 100
    gecmis10 = (fiyat / float(s.iloc[-11]) - 1) * 100
    ema5 = float(s.ewm(span=5).mean().iloc[-1])
    ema10 = float(s.ewm(span=10).mean().iloc[-1])
    r = rsi(s)

    egim = (fiyat - float(s.iloc[-11])) / 10
    gelecek10 = (egim * 10 * 0.5) / fiyat * 100

    emtia5 = 0
    if e is not None and len(e) > 6:
        emtia5 = (float(e.iloc[-1]) / float(e.iloc[-6]) - 1) * 100

    oy1 = gecmis10 > 0 and fiyat > ema10
    oy2 = fiyat > ema5 and 45 <= r <= 68
    oy3 = gelecek10 > 0 and emtia5 > 0
    oy = sum([oy1, oy2, oy3])

    karar = "AL" if oy >= 2 else ("ALMA" if oy == 0 else "BEKLE")

    return (
        f"{ad} ({bilgi['ad']})\n"
        f"Bugün: {fiyat:.2f} ({gunluk:+.2f}%)\n"
        f"Geçmiş 10 gün: {gecmis10:+.2f}% "
        f"{'yukarı' if oy1 else 'zayıf'}\n"
        f"Bugünkü güç: RSI {r:.0f}, "
        f"EMA5 {'üstünde' if fiyat > ema5 else 'altında'}\n"
        f"Gelecek 10 gün tahmini: {gelecek10:+.2f}%\n"
        f"{bilgi['ad']} emtia 5 gün: {emtia5:+.2f}%\n"
        f"Oy: {oy}/3\n"
        f"KARAR: {karar}"
    )

mesajlar = ["BYF ANALİST RAPORU"]
for ad, bilgi in SEMBOLLER.items():
    mesajlar.append(analiz(ad, bilgi))

telegram_gonder("\n\n".join(mesajlar))
print("Gönderildi")