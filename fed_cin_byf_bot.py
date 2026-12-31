import os, json, requests
import yfinance as yf

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT = os.environ["TELEGRAM_CHAT_ID"]
FRED = os.environ.get("FRED_API_KEY", "")

def telegram(mesaj):
    r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                  data={"chat_id": CHAT, "text": mesaj}, timeout=30)
    print("Telegram cevap:", r.status_code, r.text)
def fed():
    try:
        r=requests.get("https://markets.newyorkfed.org/api/rates/unsecured/effr/last/5.json",timeout=15).json()["refRates"][0];return float(r["percentRate"]),r["effectiveDate"]
        r = requests.get("https://api.stlouisfed.org/fred/series/observations",
            params={"series_id":"DFF","api_key":FRED,"file_type":"json",
                    "sort_order":"desc","limit":5}, timeout=30).json()
        for o in r["observations"]:
            if o["value"] != ".":
                return float(o["value"]), o["date"]
    except Exception:
        pass
    return None, None

def cin():
    try:
        with open("makro_cin.json", encoding="utf-8") as f:
            d = json.load(f)
        return float(d["cin_pmi"]), float(d["onceki_pmi"])
    except Exception:
        return 50.3, 49.8

def analiz(ad, kod):
    try:
        h = yf.Ticker(kod).history(period="3mo")["Close"].dropna()
        fiyat = float(h.iloc[-1])
        ema10 = float(h.ewm(span=10, adjust=False).mean().iloc[-1])
        deg10 = (fiyat / float(h.iloc[-11]) - 1) * 100
        fark = h.diff()
        kazanc = fark.clip(lower=0).rolling(14).mean().iloc[-1]
        kayip = (-fark.clip(upper=0)).rolling(14).mean().iloc[-1]
        rsi = 100 if kayip == 0 else 100 - 100 / (1 + kazanc / kayip)
        puan = 0
        puan += 1 if fiyat > ema10 else -1
        puan += 1 if deg10 > 0 else -1
        puan += 1 if 50 < rsi < 70 else (-1 if rsi >= 70 or rsi < 40 else 0)
        sonuc = "AL 🟢" if puan >= 2 else ("SAT 🔴" if puan <= -2 else "BEKLE 🟡")
        return f"{ad}: {fiyat:.2f}\nEMA10: {ema10:.2f} | RSI: {rsi:.0f} | 10G: %{deg10:.1f}\nSonuç: {sonuc} (puan {puan})"
    except Exception as e:
        return f"{ad}: veri alınamadı ({e})"
def analiz_tv(ad, kod):
    try:
        r = requests.post("https://scanner.tradingview.com/turkey/scan", json={"symbols": {"tickers": [kod], "query": {"types": []}}, "columns": ["close", "EMA10", "RSI", "Mom", "Perf.W"]}, headers={"User-Agent": "Mozilla/5.0", "Origin": "https://www.tradingview.com", "Referer": "https://www.tradingview.com/"}, timeout=20)
        print("TV cevap:", r.status_code, r.text[:200])
        fiyat, ema10, rsi, mom, perfw = r.json()["data"][0]["d"]
        fiyat, ema10, rsi = float(fiyat), float(ema10), float(rsi)
        deg10 = float(mom) / (fiyat - float(mom)) * 100 if mom is not None else float(perfw)
        puan = (1 if fiyat > ema10 else -1) + (1 if deg10 > 0 else -1) + (1 if 50 < rsi < 70 else (-1 if rsi >= 70 else 0))
        sonuc = "AL 🟢" if puan >= 2 else ("SAT 🔴" if puan <= -2 else "BEKLE 🟡")
        return f"{ad}: {fiyat:.2f}\nEMA10: {ema10:.2f} | RSI: {rsi:.0f} | 10G: %{deg10:.1f}\nSonuç: {sonuc} (puan {puan})"
    except Exception as e:
        return f"{ad}: veri alınamadı ({e})"
faiz, tarih = fed()
pmi, onceki = cin()

mesaj = "📊 10 GÜNLÜK ANALİST RAPORU\n\n"
mesaj += f"🇺🇸 Fed faizi (DFF): %{faiz} ({tarih})\n" if faiz else "🇺🇸 Fed faizi: alınamadı\n"
mesaj += f"🇨🇳 Çin PMI: {pmi} (önceki {onceki}) {'genişleme 🟢' if pmi >= 50 else 'daralma 🔴'}\n\n"
mesaj += analiz_tv("GMSTR", "BIST:GMSTR") + "\n\n"
mesaj += analiz_tv("GLDTR", "BIST:GLDTR") + "\n\n"
mesaj += analiz("USDTR", "USDTRY=X")
mesaj += "\n\n⚠️ Yatırım tavsiyesi değildir."

telegram(mesaj)
print("Gönderildi")
