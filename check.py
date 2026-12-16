import os
import requests


def mexc():
    r = requests.get("https://api.mexc.com/api/v3/ticker/24hr", timeout=15).json()
    out = {}
    for x in r:
        s = x["symbol"]
        if s.endswith("USDT"):
            out[s[:-4]] = (float(x["lastPrice"]), float(x["quoteVolume"]))
    return out


def lbank():
    r = requests.get("https://api.lbkex.com/v2/ticker/24hr.json", timeout=15).json()
    out = {}
    for x in r["data"]:
        s = x["symbol"]
        if s.endswith("_usdt"):
            t = x["ticker"]
            out[s[:-5].upper()] = (float(t["latest"]), float(t["turnover"]))
    return out


def send_telegram(text):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("Telegram credentials not found in env.")
        return

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
    }
    try:
        res = requests.post(url, json=payload, timeout=15)
        if res.status_code != 200:
            print("Telegram send failed:", res.text)
    except Exception as e:
        print("Telegram error:", e)


a, b = mexc(), lbank()
print("MEXC pairs:", len(a), "| LBank pairs:", len(b))

rows = []
for k in a.keys() & b.keys():
    pa, va = a[k]
    pb, vb = b[k]
    if pa > 0 and pb > 0 and va > 500 and vb > 500:
        sp = abs(pa - pb) / min(pa, pb) * 100
        rows.append((sp, k, pa, pb))

rows.sort(reverse=True)

lines = []
for sp, k, pa, pb in rows[:10]:
    line = f"{k}: MEXC {pa} | LBank {pb} | spread {sp:.2f}%"
    print(line)
    lines.append(line)

if lines:
    msg = "📊 Top Spread Alerts (MEXC vs LBank)\n\n" + "\n".join(lines)
    send_telegram(msg)
