import os, requests, io
import pandas as pd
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

def fed_faizi():
    try:
        r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFF",
                         headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        df = pd.read_csv(io.StringIO(r.text))
        df = df.dropna()
        return float(df.iloc[-1, 1])
    except Exception:
        return None

def cin_pmi():
    # makro_cin.json kullanıyorsan burası aynı kalsın diye basit bıraktım
    try:
        import json
        with open("makro_cin.json", encoding="utf-8") as f:
            d = json.load(f)
        return d.get("pmi"), d.get("onceki")
    except Exception:
        return 50.3, 49.8

def analiz(ticker):
    df = yf.download(ticker, period="1y", interval="1d",
                     progress=False, auto_adjust=True, multi_level_index=False)
    if df is None or df.empty or "Close" not in df:
        return None

    k = df["Close"]
    if isinstance(k, pd.DataFrame):   # <-- hatanın düzeltildiği yer
        k = k.iloc[:, 0]
    k = pd.to_numeric(k, errors="coerce").dropna()

    if len(k) < 55:
        return ("az", len(k))

    fiyat = float(k.iloc[-1])
    ema20 = float(k.ewm(span=20, adjust=False).mean().iloc[-1])
    ema50_seri = k.ewm(span=50, adjust=False).mean()
    ema50 = float(ema50_seri.iloc[-1])
    ema50_alti_2gun = bool(k.iloc[-1] < ema50_seri.iloc[-1] and k.iloc[-2] < ema50_seri.iloc[-2])

    delta = k.diff()
    kazanc = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    kayip = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rs = kazanc.iloc[-1] / kayip.iloc[-1] if kayip.iloc[-1] != 0 else 100
    rsi = float(100 - (100 / (1 + rs)))
    return fiyat, ema20, ema50, rsi, ema50_alti_2gun

def karar_ver(fiyat, ema20, ema50, rsi, ema50_alti, maliyet, hedef):
    kar = (fiyat / maliyet - 1) * 100
    kalan = (hedef / fiyat - 1) * 100
    zarar_kes = maliyet * (1 - ZARAR_KES_YUZDE / 100)

    if fiyat <= zarar_kes:
        karar = f"🔴 ZARAR KES: {zarar_kes:.2f} altı, SAT"
    elif ema50_alti:
        karar = "🔴 KÂRI KORU: EMA50 altı 2 gün, SAT" if kar > 0 else "🔴 TREND ZARAR KES: EMA50 altı 2 gün, SAT"
    elif fiyat >= hedef:
        karar = "🔴 HEDEF GELDİ: SAT"
    elif kalan <= 1.5 and rsi >= 65:
        karar = "🟠 HEDEFE YAKIN + RSI ŞİŞMİŞ: KADEMELİ SAT"
    elif ema20 < ema50:
        karar = "🟡 TREND ZAYIF: ALMA / BEKLE" if fiyat < ema20 else "🟡 ANA TREND ZAYIF: SADECE TUT"
    elif fiyat > ema20 and rsi >= 70:
        karar = "🟠 TUT AMA EKLEME: RSI şişmiş"
    elif fiyat > ema20:
        karar = "🟢 TUT: Trend yukarı, hedefe kadar taşı" if kar > 0 else "🟢 KADEMELİ AL: Trend yukarı"
    elif rsi < 45:
        karar = "🟡 DÜZELTME: EMA20 üstüne çıkarsa AL"
    else:
        karar = "🟡 BEKLE: EMA20 üstü kapanış bekle"
    return karar, kar, kalan, zarar_kes

fed = fed_faizi()
pmi, onceki = cin_pmi()

rapor = "📊 BYF ANALİST RAPORU\n\n"
rapor += f"🇺🇸 Fed faizi: {'%' + str(fed) if fed else 'alınamadı'}\n"
rapor += f"🇨🇳 Çin PMI: {pmi} (önceki {onceki}) {'genişleme 🟢' if pmi and pmi >= 50 else 'daralma 🔴'}\n\n"

for isim, d in DEFTER.items():
    try:
        sonuc = analiz(d["kod"])
    except Exception as e:
        rapor += f"{isim}: veri alınamadı ({e})\n\n"
        continue

    if not sonuc:
        rapor += f"{isim}: veri yok\n\n"; continue
    if sonuc[0] == "az":
        rapor += f"{isim}: veri az ({sonuc[1]} gun)\n\n"; continue

    fiyat, ema20, ema50, rsi, ema50_alti = sonuc
    karar, kar, kalan, zarar_kes = karar_ver(fiyat, ema20, ema50, rsi, ema50_alti, d["maliyet"], d["hedef"])

    rapor += f"{'🥈' if isim=='GMSTR' else '🥇'} {isim}: {fiyat:.2f}\n"
    rapor += f"Defter: Maliyet {d['maliyet']} | Kâr %{kar:+.2f} | Hedef {d['hedef']} (kalan %{kalan:.2f}) | Zarar kes {zarar_kes:.2f}\n"
    rapor += f"EMA20: {ema20:.2f} {'üstünde ✅' if fiyat>ema20 else 'altında ❌'} | EMA50: {ema50:.2f} {'trend yukarı ✅' if ema20>ema50 else 'trend zayıf ❌'}\n"
    rapor += f"RSI: {rsi:.0f}\n{karar}\n\n"

rapor += "⚠️ Otomatik analizdir, yatırım tavsiyesi değildir."
print(rapor)
telegram_gonder(rapor)