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
    df = yf.download(ticker, period="3mo", interval="1d",
                     auto_adjust=True, progress=False)
    if df is None or df.empty:
        return None
    s = df["Close"]
    if isinstance(s, pd.DataFrame):
        s = s.iloc[:, 0]
    return s.dropna()

def rsi(s, n=14):
    d = s.diff()
    kazanc = d.clip(lower=0).rolling(n).mean()
    kayip = (-d.clip(upper=0)).rolling(n).mean()
    rs = kazanc / kayip.replace(0, pd.NA)
    return float((100 - 100 / (1 + rs)).iloc[-1])

def analiz(ad, bilgi):
    s = kapanis(bilgi["kod"])
    e = kapanis(bilgi["emtia"])
    if s is None or len(s) < 25:
        return f"{ad}: Veri yok"

    fiyat = float(s.iloc[-1])
    onceki = float(s.iloc[-2])
    gunluk = (fiyat / onceki - 1) * 100

    gecmis10 = (fiyat / float(s.iloc[-11]) - 1) * 100
    ema5 = float(s.ewm(span=5).mean().iloc[-1])
    ema10 = float(s.ewm(span=10).mean().iloc[-1])
    r = rsi(s)

    # Gelecek 10 gün tahmini: son 10 gün eğimi, yarıya indirilmiş
    egim = (fiyat - float(s.iloc[-11])) / 10
    gelecek10 = (egim * 10 * 0.5) / fiyat * 100

    emtia5 = 0
    if e is not None and len(e) > 6:
        emtia5 = (float(e.iloc[-1]) / float(e.iloc[-6]) - 1) * 100

    # 3 oy
    oy1 = gecmis10 > 0 and fiyat > ema10
    oy2 = fiyat > ema5 and 45 <= r <= 68
    oy3 = gelecek10 > 0 and emtia5 > 0
    oy = sum([oy1, oy2, oy3])

    if oy >= 2:
        karar = "AL"
    elif oy == 0:
        karar = "ALMA"
    else:
        karar = "BEKLE"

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