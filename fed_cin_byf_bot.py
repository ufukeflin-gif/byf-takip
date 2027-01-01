import os, requests
import pandas as pd
import yfinance as yf

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

SEMBOLLER = {
    "GMSTR": {"emtia": "SI=F", "ad": "Gümüş"},
    "GLDTR": {"emtia": "GC=F", "ad": "Altın"},
}

def telegram_gonder(m):
    requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        data={"chat_id": CHAT_ID, "text": m},
        timeout=15,
    )

def kapanis(ticker):
    df = yf.Ticker(ticker).history(period="6mo", interval="1d")
    if df is None or df.empty:
        return None
    s = pd.to_numeric(df["Close"], errors="coerce").dropna()
    s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
    return s[~s.index.duplicated(keep="last")]

def rsi(s, n=14):
    d = s.diff()
    kazanc = d.clip(lower=0).rolling(n).mean()
    kayip = (-d.clip(upper=0)).rolling(n).mean()
    kayip = kayip.replace(0, 0.000001)
    deger = (100 - 100 / (1 + kazanc / kayip)).iloc[-1]
    return 50.0 if pd.isna(deger) else float(deger)

def plan_yap(karar, gunluk):
    if karar == "AL" and gunluk > 3:
        return ("Plan: Şimdi %50 al\n"
                "Plan: %3 düşerse kalan %50 al\n"
                "Plan: %3 uçarsa kovalama yok")
    if karar == "AL":
        return ("Plan: Şimdi %70 al\n"
                "Plan: %2 düşerse kalan %30 al")
    if karar == "BEKLE":
        return ("Plan: Şimdi alma\n"
                "Plan: Oy 2/3 olursa al")
    return ("Plan: Alma\n"
            "Plan: Oy en az 2/3 olunca tekrar bak")

def risk_olc(s):
    getiriler = s.pct_change().tail(10) * 100
    en_sert = float(getiriler.min())
    oynaklik = float(getiriler.std())
    if en_sert < -4 or oynaklik > 2.5:
        risk = "Yüksek"
    elif en_sert < -2 or oynaklik > 1.2:
        risk = "Orta"
    else:
        risk = "Düşük"
    return risk, en_sert

def analiz(ad, bilgi, dolar):
    e = kapanis(bilgi["emtia"])
    if e is None or dolar is None:
        return f"{ad}: Veri yok"

    df = pd.concat([e, dolar], axis=1, join="inner").dropna()
    s = df.iloc[:, 0] * df.iloc[:, 1]
    if len(s) < 25:
        return f"{ad}: Veri yok (satır {len(s)})"

    fiyat = float(s.iloc[-1])
    gunluk = (fiyat / float(s.iloc[-2]) - 1) * 100
    gecmis10 = (fiyat / float(s.iloc[-11]) - 1) * 100
    ema5 = float(s.ewm(span=5).mean().iloc[-1])
    ema10 = float(s.ewm(span=10).mean().iloc[-1])
    r = rsi(s)
    risk, en_sert = risk_olc(s)

    egim = (fiyat - float(s.iloc[-11])) / 10
    gelecek10 = (egim * 10 * 0.5) / fiyat * 100
    emtia5 = (float(e.iloc[-1]) / float(e.iloc[-6]) - 1) * 100

    oy1 = gecmis10 > 0 and fiyat > ema10
    oy2 = fiyat > ema5 and 45 <= r <= 68
    oy3 = gelecek10 > 0 and emtia5 > 0
    oy = sum([oy1, oy2, oy3])
    karar = "AL" if oy >= 2 else ("ALMA" if oy == 0 else "BEKLE")

    return (
        f"{ad} ({bilgi['ad']} TL yönü)\n"
        f"Bugün: {gunluk:+.2f}%\n"
        f"Geçmiş 10 gün: {gecmis10:+.2f}% "
        f"{'yukarı' if oy1 else 'zayıf'}\n"
        f"Bugünkü güç: RSI {r:.0f}, "
        f"EMA5 {'üstünde' if fiyat > ema5 else 'altında'}\n"
        f"Gelecek 10 gün tahmini: {gelecek10:+.2f}%\n"
        f"{bilgi['ad']} dolar 5 gün: {emtia5:+.2f}%\n"
        f"Risk: {risk} "
        f"(en sert düşüş {en_sert:.2f}%)\n"
        f"Oy: {oy}/3\n"
        f"KARAR: {karar}\n"
        f"{plan_yap(karar, gunluk)}"
    )

dolar = kapanis("USDTRY=X")
mesajlar = ["BYF ANALİST RAPORU"]
for ad, bilgi in SEMBOLLER.items():
    mesajlar.append(analiz(ad, bilgi, dolar))

telegram_gonder("\n\n".join(mesajlar))
print("Gönderildi")