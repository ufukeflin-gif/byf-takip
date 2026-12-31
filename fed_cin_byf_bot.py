import os, requests
import yfinance as yf

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

DEFTER = {
    "GMSTR": {"kod": "GMSTR.IS", "maliyet": 410.00, "hedef": 445.00},
    "GLDTR": {"kod": "GLDTR.IS", "maliyet": 499.90, "hedef": 520.00},
}
ZARAR_KES_YUZDE = 5

def telegram_gonder(mesaj):
    requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                  data={"chat_id": CHAT_ID, "text": mesaj}, timeout=15)

def analiz(ticker):
    df = yf.download(ticker, period="6mo", interval="1d",
                     progress=False, auto_adjust=True)
    if df.empty:
        return None
    k = df["Close"].squeeze()
    fiyat = float(k.iloc[-1])
    ema20 = float(k.ewm(span=20, adjust=False).mean().iloc[-1])
    ema50_seri = k.ewm(span=50, adjust=False).mean()
    ema50 = float(ema50_seri.iloc[-1])
    ema50_alti_2gun = bool(k.iloc[-1] < ema50_seri.iloc[-1] and
                           k.iloc[-2] < ema50_seri.iloc[-2])
    delta = k.diff()
    kazanc = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    kayip = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rs = kazanc.iloc[-1] / kayip.iloc[-1] if kayip.iloc[-1] != 0 else 100
    rsi = float(100 - (100 / (1 + rs)))
    return fiyat, ema20, ema50, rsi, ema50_alti_2gun

def karar_ver(fiyat, ema20, ema50, rsi, ema50_alti_2gun, maliyet, hedef):
    kar = (fiyat / maliyet - 1) * 100
    hedefe_kalan = (hedef / fiyat - 1) * 100
    zarar_kes = maliyet * (1 - ZARAR_KES_YUZDE / 100)
    if fiyat <= zarar_kes:
        return f"🔴 ZARAR KES: {zarar_kes:.2f} alti, SAT", kar, hedefe_kalan, zarar_kes
    if ema50_alti_2gun:
        if kar > 0:
            return "🔴 KARI KORU: EMA50 alti 2 gun, SAT", kar, hedefe_kalan, zarar_kes
        return "🔴 TREND ZARAR KES: EMA50 alti 2 gun, SAT", kar, hedefe_kalan, zarar_kes
    if fiyat >= hedef:
        return "🔴 HEDEF GELDI: SAT", kar, hedefe_kalan, zarar_kes
    if hedefe_kalan <= 1.5 and rsi >= 65:
        return "🟠 HEDEFE YAKIN + RSI SISMIS: KADEMELI SAT", kar, hedefe_kalan, zarar_kes
    if ema20 < ema50:
        if fiyat < ema20:
            return "🟡 TREND ZAYIF: ALMA / BEKLE", kar, hedefe_kalan, zarar_kes
        return "🟡 EMA20 USTU AMA ANA TREND ZAYIF: SADECE TUT", kar, hedefe_kalan, zarar_kes
    if fiyat > ema20 and rsi < 70:
        if kar > 0:
            return "🟢 TUT: Trend yukari, hedefe kadar tasi", kar, hedefe_kalan, zarar_kes
        return "🟢 KADEMELI AL: Trend yukari, maliyet alti", kar, hedefe_kalan, zarar_kes
    if fiyat > ema20 and rsi >= 70:
        return "🟠 TUT AMA EKLEME: RSI sismis", kar, hedefe_kalan, zarar_kes
    if fiyat < ema20 and rsi < 45:
        return "🟡 DUZELTME: EMA20 ustune cikarsa AL", kar, hedefe_kalan, zarar_kes
    return "🟡 BEKLE: EMA20 ustu kapanis bekle", kar, hedefe_kalan, zarar_kes

rapor = "📊 GUNLUK SINYAL + DEFTER\n\n"

for isim, d in DEFTER.items():
    sonuc = analiz(d["kod"])
    if not sonuc:
        rapor += f"{isim}: Veri yok\n\n"
        continue
    fiyat, ema20, ema50, rsi, ema50_alti = sonuc
    karar, kar, kalan, zarar_kes = karar_ver(
        fiyat, ema20, ema50, rsi, ema50_alti, d["maliyet"], d["hedef"])
    rapor += f"{'🥈' if isim=='GMSTR' else '🥇'} {isim}: {fiyat:.2f}\n"
    rapor += f"Defter: Maliyet {d['maliyet']} | Kar %{kar:+.2f}\n"
    rapor += f"Hedef {d['hedef']} (kalan %{kalan:.2f}) | Zarar kes {zarar_kes:.2f}\n"
    rapor += f"EMA20: {ema20:.2f} {'ustunde ✅' if fiyat>ema20 else 'altinda ❌'} | "
    rapor += f"EMA50: {ema50:.2f} {'trend yukari ✅' if ema20>ema50 else 'trend zayif ❌'}\n"
    rapor += f"RSI: {rsi:.0f} {'sismis ⚠️' if rsi>=70 else 'ucuz 🟢' if rsi<=30 else 'normal'}\n"
    rapor += f"{karar}\n\n"

rapor += "Otomatik analizdir, yatirim tavsiyesi degildir."
print(rapor)
telegram_gonder(rapor)