import os
import requests
import yfinance as yf

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

SEMBOLLER = {
    "GMSTR": {"kod": "GMSTR.IS", "ad": "Gümüş TL yönü", "emtia": "SI=F", "emtia_ad": "Gümüş dolar"},
    "GLDTR": {"kod": "GLDTR.IS", "ad": "Altın TL yönü", "emtia": "GC=F", "emtia_ad": "Altın dolar"},
    "USDTR": {"kod": "USDTR.IS", "ad": "Dolar TL yönü", "emtia": "TRY=X", "emtia_ad": "Dolar TL"},
}

def veri_al(kod):
    try:
        d = yf.Ticker(kod).history(period="3mo", interval="1d", auto_adjust=False)
        if d is None or d.empty:
            return []
        return [float(x) for x in d["Close"].dropna().tolist()]
    except Exception:
        return []

def yuzde(yeni, eski):
    return ((yeni / eski) - 1) * 100 if eski else 0

def ema(fiyatlar, gun=5):
    k = 2 / (gun + 1)
    e = fiyatlar[0]
    for f in fiyatlar[1:]:
        e = f * k + e * (1 - k)
    return e

def rsi(fiyatlar, gun=14):
    if len(fiyatlar) < gun + 1:
        return 50
    kazanc, kayip = [], []
    for i in range(-gun, 0):
        fark = fiyatlar[i] - fiyatlar[i - 1]
        kazanc.append(max(fark, 0))
        kayip.append(max(-fark, 0))
    ort_kayip = sum(kayip) / gun
    if ort_kayip == 0:
        return 100
    rs = (sum(kazanc) / gun) / ort_kayip
    return 100 - (100 / (1 + rs))

def analiz(ad, bilgi):
    f = veri_al(bilgi["kod"])
    e = veri_al(bilgi["emtia"])
    if len(f) < 15:
        return f"{ad}: Veri yok", "VERİ YOK"

    bugun = yuzde(f[-1], f[-2])
    gecmis10 = yuzde(f[-1], f[-11])
    emtia5 = yuzde(e[-1], e[-6]) if len(e) >= 6 else 0
    r = rsi(f)
    ema5 = ema(f, 5)
    ustunde = f[-1] > ema5

    gunluk = [yuzde(f[i], f[i-1]) for i in range(len(f)-10, len(f))]
    en_sert = min(gunluk)
    risk = "Yüksek" if en_sert <= -2 else "Orta" if en_sert <= -1 else "Düşük"

    gelecek10 = (gecmis10 * 0.4) + (emtia5 * 0.4)
    gelecek10 = max(-5, min(5, gelecek10))

    oy = 0
    if gecmis10 > 0: oy += 1
    if ustunde and 40 <= r <= 65: oy += 1
    if emtia5 > 0: oy += 1

    if oy == 3 and bugun >= 3:
        karar = "AL ama KOVALAMA"
        plan = ["Şimdi en fazla %25 al", "%3 düşerse %50 daha al", "Düşmezse kalanı alma", "Stop: -%4", "Hedef: +%4 olunca yarısını sat"]
        ozet = "BEKLE / KÜÇÜK AL"
    elif oy >= 2:
        karar = "AL"
        plan = ["Şimdi %50 al", "%3 düşerse kalan %50 al", "%3 uçarsa kovalama yok", "Stop: -%4", "Hedef: +%4 olunca yarısını sat"]
        ozet = "AL"
    elif oy == 1:
        karar = "BEKLE"
        plan = ["Alma", "Oy 2/3 olunca tekrar bak"]
        ozet = "BEKLE"
    else:
        karar = "ALMA"
        plan = ["Alma", "Oy en az 2/3 olunca tekrar bak"]
        ozet = "ALMA"

    yon = "yukarı" if gecmis10 > 0 else "zayıf"
    ema_yazi = "EMA5 üstünde" if ustunde else "EMA5 altında"

    metin = f"""{ad} ({bilgi['ad']})
Bugün: {bugun:+.2f}%
Geçmiş 10 gün: {gecmis10:+.2f}% {yon}
Bugünkü güç: RSI {r:.0f}, {ema_yazi}
Gelecek 10 gün tahmini: {gelecek10:+.2f}%
{bilgi['emtia_ad']} 5 gün: {emtia5:+.2f}%
Risk: {risk} (en sert düşüş {en_sert:.2f}%)
Oy: {oy}/3
KARAR: {karar}"""
    for p in plan:
        metin += f"\nPlan: {p}"
    return metin, ozet

sonuclar = []
ozetler = []
for ad, bilgi in SEMBOLLER.items():
    metin, ozet = analiz(ad, bilgi)
    sonuclar.append(metin)
    ozetler.append(f"- {ad}: {ozet}")

rapor = "BYF ANALİST RAPORU\n\nÖZET\n" + "\n".join(ozetler) + "\n\n" + "\n\n".join(sonuclar)
print(rapor)

if TOKEN and CHAT_ID:
    requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        data={"chat_id": CHAT_ID, "text": rapor},
        timeout=20,
    )