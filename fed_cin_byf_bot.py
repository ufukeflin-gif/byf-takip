import os
import requests
import yfinance as yf

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

def veri_al(kod):
    try:
        d = yf.Ticker(kod).history(period="6mo", interval="1d", auto_adjust=False)
        if d is None or d.empty:
            return []
        return [float(x) for x in d["Close"].dropna().tolist()]
    except Exception:
        return []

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
    if kayip == 0:
        return 100
    return 100 - (100 / (1 + kazanc / kayip))

gumus = veri_al("SI=F")
altin = veri_al("GC=F")
dolar = veri_al("TRY=X")

def tl_yonu(emtia):
    n = min(len(emtia), len(dolar))
    return [emtia[-n+i] * dolar[-n+i] for i in range(n)]

SEMBOLLER = {
    "GMSTR": {"ad": "Gümüş TL yönü", "fiyat": tl_yonu(gumus), "emtia": gumus, "emtia_ad": "Gümüş dolar"},
    "GLDTR": {"ad": "Altın TL yönü", "fiyat": tl_yonu(altin), "emtia": altin, "emtia_ad": "Altın dolar"},
    "USDTR": {"ad": "Dolar TL yönü", "fiyat": dolar, "emtia": dolar, "emtia_ad": "Dolar TL"},
}

def analiz(ad, b):
    f, e = b["fiyat"], b["emtia"]
    if len(f) < 15:
        return f"{ad}: Veri yok", "VERİ YOK"

    bugun = yuzde(f[-1], f[-2])
    gecmis10 = yuzde(f[-1], f[-11])
    emtia5 = yuzde(e[-1], e[-6]) if len(e) >= 6 else 0
    r = rsi(f)
    ustunde = f[-1] > ema(f)
    en_sert = min(yuzde(f[i], f[i-1]) for i in range(len(f)-10, len(f)))
    risk = "Yüksek" if en_sert <= -2 else "Orta" if en_sert <= -1 else "Düşük"
    gelecek10 = max(-5, min(5, gecmis10 * 0.4 + emtia5 * 0.4))

    # USDTR'de RSI oyu farklı: yüksek RSI ceza değil
    if ad == "USDTR":
        guc_oyu = ustunde
    else:
        guc_oyu = ustunde and 40 <= r <= 65

    oy = (gecmis10 > 0) + guc_oyu + (emtia5 > 0)

    # Şişmiş kuralı sadece GMSTR ve GLDTR için
    if ad != "USDTR" and r > 70:
        karar, ozet = "BEKLE - ŞİŞMİŞ", "BEKLE"
        plan = ["Alma, RSI çok yüksek", "RSI 65 altına inince tekrar bak"]
    elif oy == 3 and bugun >= 3:
        karar, ozet = "AL ama KOVALAMA", "BEKLE / KÜÇÜK AL"
        plan = ["Şimdi en fazla %25 al", "%3 düşerse %50 daha al", "Düşmezse kalanı alma", "Stop: -%4", "Hedef: +%4 olunca yarısını sat"]
    elif oy >= 2:
        karar, ozet = "AL", "AL"
        plan = ["Şimdi %50 al", "%3 düşerse kalan %50 al", "%3 uçarsa kovalama yok", "Stop: -%4", "Hedef: +%4 olunca yarısını sat"]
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
KARAR: {karar}"""
    for p in plan:
        metin += f"\nPlan: {p}"
    return metin, ozet

sonuclar, ozetler = [], []
for ad, b in SEMBOLLER.items():
    m, o = analiz(ad, b)
    sonuclar.append(m)
    ozetler.append(f"- {ad}: {o}")

rapor = "BYF ANALİST RAPORU\n\nÖZET\n" + "\n".join(ozetler) + "\n\n" + "\n\n".join(sonuclar)
print(rapor)

if TOKEN and CHAT_ID:
    requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                  data={"chat_id": CHAT_ID, "text": rapor}, timeout=20)