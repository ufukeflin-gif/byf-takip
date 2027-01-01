import os
from datetime import datetime, timezone, timedelta
import requests
import yfinance as yf

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

def veri_al(kod):
    try:
        d = yf.Ticker(kod).history(period="6mo", interval="1d", auto_adjust=False)
        if d is None or d.empty:
            return [], None
        d = d.dropna(subset=["Close"])
        return [float(x) for x in d["Close"].tolist()], d.index[-1].date()
    except Exception:
        return [], None

def yuzde(yeni, eski):
    return ((yeni / eski) - 1) * 100 if eski else 0

def ema(f, gun=5):
    k = 2 / (gun + 1)
    e = f[0]
    for x in f[1:]:
        e = x * k + e * (1 - k)
    return e

def rsi(f, gun=14):
    if len(f) < gun + 1:
        return 50
    kazanc = kayip = 0
    for i in range(-gun, 0):
        fark = f[i] - f[i-1]
        kazanc += max(fark, 0)
        kayip += max(-fark, 0)
    return 100 if kayip == 0 else 100 - (100 / (1 + kazanc / kayip))

gumus, t1 = veri_al("SI=F")
altin, t2 = veri_al("GC=F")
dolar, t3 = veri_al("TRY=X")
son_tarih = max([t for t in [t1, t2, t3] if t], default=None)

def tl_yonu(emtia):
    n = min(len(emtia), len(dolar))
    return [emtia[-n+i] * dolar[-n+i] for i in range(n)] if n else []

SEMBOLLER = {
    "GMSTR": {"ad": "Gümüş TL yönü", "fiyat": tl_yonu(gumus), "emtia": gumus, "emtia_ad": "Gümüş dolar", "stop": 4, "hedef": 4, "dip": 3},
    "GLDTR": {"ad": "Altın TL yönü", "fiyat": tl_yonu(altin), "emtia": altin, "emtia_ad": "Altın dolar", "stop": 3, "hedef": 3, "dip": 2},
    "USDTR": {"ad": "Dolar TL yönü", "fiyat": dolar, "emtia": dolar, "emtia_ad": "Dolar TL", "stop": 0, "hedef": 0, "dip": 0},
}

def analiz(ad, b):
    f, e = b["fiyat"], b["emtia"]
    if len(f) < 15:
        return f"{ad}: Veri yok", "VERİ YOK"

    bugun = yuzde(f[-1], f[-2])
    gecmis10 = yuzde(f[-1], f[-11])
    gecmis5 = yuzde(f[-1], f[-6])
    emtia5 = yuzde(e[-1], e[-6]) if len(e) >= 6 else 0
    r = rsi(f)
    ustunde = f[-1] > ema(f)
    en_sert = min(yuzde(f[i], f[i-1]) for i in range(len(f)-10, len(f)))
    risk = "Yüksek" if en_sert <= -2 else "Orta" if en_sert <= -1 else "Düşük"
    gelecek10 = max(-5, min(5, gecmis10 * 0.4 + emtia5 * 0.4)) if ad != "USDTR" else max(-3, min(3, gecmis10 * 0.6))

    # Oy detayı
    if ad == "USDTR":
        oylar = [
            (gecmis10 > 0, "Geçmiş 10 gün yukarı"),
            (ustunde, "EMA5 üstünde"),
            (gecmis5 > 0, "Geçmiş 5 gün yukarı"),
        ]
    else:
        oylar = [
            (gecmis10 > 0, "Geçmiş 10 gün yukarı"),
            (ustunde and 40 <= r <= 65, "EMA5 üstünde, RSI uygun"),
            (emtia5 > 0, f"{b['emtia_ad']} 5 gün yukarı"),
        ]
    oy = sum(ok for ok, _ in oylar)
    oy_detay = "\n".join(f"{'✓' if ok else '✗'} {yazi}" for ok, yazi in oylar)

    if ad != "USDTR" and r > 70:
        karar, ozet = "BEKLE - ŞİŞMİŞ", "BEKLE"
        plan = ["Alma, RSI çok yüksek", "RSI 65 altına inince tekrar bak"]
    elif oy >= 2 and bugun >= 3:
        karar, ozet = "AL ama KOVALAMA", "BEKLE / KÜÇÜK AL"
        plan = ["Şimdi en fazla %25 al", f"%{b['dip']} düşerse %50 daha al", "Düşmezse kalanı alma",
                f"Stop: -%{b['stop']}", f"Hedef: +%{b['hedef']} olunca yarısını sat"]
    elif oy >= 2 and ad == "USDTR":
        karar, ozet = "AL", "AL"
        plan = ["Şimdi %50 al", "10 gün sonra kalan %50 al", "Stop yok, yön yukarı",
                "Geçmiş 10 gün eksiye dönerse sat"]
        if r > 70:
            plan.append("Not: RSI şişmiş, kısa vadede geri çekilebilir, o yüzden kademeli al")
    elif oy >= 2:
        karar, ozet = "AL", "AL"
        plan = ["Şimdi %50 al", f"%{b['dip']} düşerse kalan %50 al", "%3 uçarsa kovalama yok",
                f"Stop: -%{b['stop']}", f"Hedef: +%{b['hedef']} olunca yarısını sat"]
    elif oy == 1:
        karar, ozet = "BEKLE", "BEKLE"
        plan = ["Alma", "Oy 2/3 olunca tekrar bak"]
    else:
        karar, ozet = "ALMA", "ALMA"
        plan = ["Alma", "Oy en az 2/3 olunca tekrar bak"]

    metin = f"""{ad} ({b['ad']})
Bugün: {bugun:+.2f}%
Geçmiş 10 gün: {gecmis10:+.2f}% {'yukarı' if gecmis10 > 0 else 'zayıf'}
Bugünkü güç: RSI {r:.0f}, {'EMA5 üstünde' if ustunde else 'EMA5 altında'}
Gelecek 10 gün tahmini: {gelecek10:+.2f}%
{b['emtia_ad']} 5 gün: {emtia5:+.2f}%
Risk: {risk} (en sert düşüş {en_sert:.2f}%)
Oy: {oy}/3
{oy_detay}
KARAR: {karar}"""
    for p in plan:
        metin += f"\nPlan: {p}"
    return metin, ozet

sonuclar, ozetler = [], []
for ad, b in SEMBOLLER.items():
    m, o = analiz(ad, b)
    sonuclar.append(m)
    ozetler.append(f"- {ad}: {o}")

simdi = datetime.now(timezone(timedelta(hours=3)))
baslik = f"BYF ANALİST RAPORU\n{simdi:%d.%m.%Y %H:%M}"
if son_tarih:
    baslik += f"\nSon veri: {son_tarih:%d.%m.%Y}"
    if (simdi.date() - son_tarih).days > 4:
        baslik += "\nUYARI: Veri eski, piyasa kapalı olabilir"

rapor = baslik + "\n\nÖZET\n" + "\n".join(ozetler) + "\n\n" + "\n\n".join(sonuclar)
print(rapor)

if TOKEN and CHAT_ID:
    cevap = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                          data={"chat_id": CHAT_ID, "text": rapor}, timeout=20)
    print("Telegram:", "OK" if cevap.ok else cevap.text)
else:
    print("Telegram bilgisi yok")