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
def cin():
    try:
        from datetime import date, timedelta
        bas = (date.today() - timedelta(days=45)).isoformat()
        son = (date.today() + timedelta(days=1)).isoformat()
        url = f"https://economic-calendar.tradingview.com/events?from={bas}T00:00:00.000Z&to={son}T00:00:00.000Z&countries=CN"
        olaylar = requests.get(url, headers={"Origin": "https://www.tradingview.com"}, timeout=20).json()["result"]
        adaylar = [o for o in olaylar if "Manufacturing PMI" in o.get("title", "") and "Caixin" not in o.get("title", "") and "Non" not in o.get("title", "") and o.get("actual") is not None]
        son_olay = max(adaylar, key=lambda o: o["date"])
        return float(son_olay["actual"]), float(son_olay.get("previous") or son_olay["actual"])
    except Exception:
        return 49.5, 49.4

pmi, onceki = cin()
def gelecek_plan():
    try:
        from datetime import date, timedelta
        import calendar
        bugun = date.today()
        olaylar = [(date(2027, 1, 4), "Çin PMI")]
        for ek in [0, 1]:
            y = bugun.year + (bugun.month + ek - 1) // 12
            m = (bugun.month + ek - 1) % 12 + 1
            d = date(y, m, 3)
            while d.weekday() >= 5:
                d += timedelta(days=1)
            olaylar.append((d, "Türkiye enflasyonu"))
            olaylar.append((date(y, m, calendar.monthrange(y, m)[1]), "Çin PMI"))
            d = date(y, m, 1)
            while d.weekday() != 4:
                d += timedelta(days=1)
            if d.day == 1:
                d += timedelta(days=7)
            olaylar.append((d, "ABD istihdamı"))
        for d in [date(2027,1,27), date(2027,3,17), date(2027,4,28), date(2027,6,9), date(2027,7,28), date(2027,9,15), date(2027,11,17)]:
            olaylar.append((d, "Fed faiz kararı"))
        yaklasan = [f"{d.day}.{d.month} {ad}" for d, ad in sorted(set(olaylar)) if bugun <= d <= bugun + timedelta(days=10)]
        r = requests.post("https://scanner.tradingview.com/turkey/scan", json={"symbols": {"tickers": ["BIST:GMSTR", "BIST:GLDTR"], "query": {"types": []}}, "columns": ["close", "EMA10", "RSI"]}, headers={"User-Agent": "Mozilla/5.0", "Origin": "https://www.tradingview.com", "Referer": "https://www.tradingview.com/"}, timeout=20)
        veri = {x["s"]: x["d"] for x in r.json()["data"]}
        h = yf.Ticker("USDTRY=X").history(period="3mo")["Close"].dropna()
        fark = h.diff()
        kazanc = fark.clip(lower=0).rolling(14).mean().iloc[-1]
        kayip = (-fark.clip(upper=0)).rolling(14).mean().iloc[-1]
        usd_rsi = 100 - 100 / (1 + kazanc / kayip)
        def durum(ad, fiyat, ema, rsi):
            fiyat, ema, rsi = float(fiyat), float(ema), float(rsi)
            if fiyat > ema and rsi >= 70:
                return f"{ad}: {ema:.2f} üstünde güçlü ama RSI {rsi:.0f} şişmiş, dikkat."
            if fiyat > ema:
                return f"{ad}: {ema:.2f} üstünde güçlü, üstünde kaldıkça olumlu."
            return f"{ad}: {ema:.2f} altında zayıf, üstüne çıkarsa toparlanma başlar."
        satirlar = ["🔮 GELECEK 10 GÜN PLANI", durum("GMSTR", *veri["BIST:GMSTR"]), durum("GLDTR", *veri["BIST:GLDTR"]), durum("USDTR", h.iloc[-1], h.ewm(span=10).mean().iloc[-1], usd_rsi), "Yaklaşan veri: " + (", ".join(yaklasan) if yaklasan else "10 gün içinde büyük veri yok")]
        return "\n".join(satirlar)
    except Exception as e:
        return f"Gelecek planı alınamadı ({e})"
mesaj = "📊 20 GÜNLÜK ANALİST RAPORU\n\n"
def bugun_plan():
    try:
        r = requests.post("https://scanner.tradingview.com/turkey/scan", json={"symbols": {"tickers": ["BIST:GMSTR", "BIST:GLDTR"], "query": {"types": []}}, "columns": ["close", "EMA10", "RSI"]}, headers={"User-Agent": "Mozilla/5.0", "Origin": "https://www.tradingview.com", "Referer": "https://www.tradingview.com/"}, timeout=20)
        veri = {x["s"]: x["d"] for x in r.json()["data"]}
        h = yf.Ticker("USDTRY=X").history(period="3mo")["Close"].dropna()
        fark = h.diff()
        kazanc = fark.clip(lower=0).rolling(14).mean().iloc[-1]
        kayip = (-fark.clip(upper=0)).rolling(14).mean().iloc[-1]
        usd_rsi = 100 - 100 / (1 + kazanc / kayip)
        def aksiyon(ad, fiyat, ema, rsi):
            fiyat, ema, rsi = float(fiyat), float(ema), float(rsi)
            if fiyat > ema and rsi >= 70:
                return f"{ad}: {ema:.2f} üstünde ama şişmiş (RSI {rsi:.0f}), yeni alımda acele etme."
            if fiyat > ema:
                return f"{ad}: {ema:.2f} üstünde kaldıkça olumlu, altına sarkarsa bekle."
            if rsi < 40:
                return f"{ad}: {ema:.2f} altında zayıf, üstüne çıkmadan alım yapma."
            return f"{ad}: {ema:.2f} üstüne çıkarsa toparlanma başlar, çıkmadan bekle."
        satirlar = ["📍 BUGÜN NE YAPMALI", aksiyon("GMSTR", *veri["BIST:GMSTR"]), aksiyon("GLDTR", *veri["BIST:GLDTR"]), aksiyon("USDTR", h.iloc[-1], h.ewm(span=10).mean().iloc[-1], usd_rsi)]
        return "\n".join(satirlar)
    except Exception as e:
        return f"Bugün planı alınamadı ({e})"
mesaj += f"🇺🇸 Fed faizi (DFF): %{faiz} ({tarih})\n" if faiz else "🇺🇸 Fed faizi: alınamadı\n"
mesaj += f"🇨🇳 Çin PMI: {pmi} (önceki {onceki}) {'genişleme 🟢' if pmi >= 50 else 'daralma 🔴'}\n\n"
mesaj += analiz_tv("GMSTR", "BIST:GMSTR") + "\n\n"
mesaj += analiz_tv("GLDTR", "BIST:GLDTR") + "\n\n"
mesaj += analiz("USDTR", "USDTRY=X")
mesaj += "\n\n" + bugun_plan()
mesaj += "\n\n" + gelecek_plan()
mesaj += "\n\n⚠️ Yatırım tavsiyesi değildir."

telegram(mesaj)
print("Gönderildi")
