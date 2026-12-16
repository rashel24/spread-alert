import os
import requests


def mexc():
    try:
        resp = requests.get("https://api.mexc.com/api/v3/ticker/24hr", timeout=15)
        resp.raise_for_status()
        r = resp.json()
        out = {}
        for x in r:
            s = x.get("symbol", "")
            if s.endswith("USDT"):
                out[s[:-4]] = (float(x["lastPrice"]), float(x["quoteVolume"]))
        return out
    except Exception as e:
        print("MEXC error:", e)
        return {}


def lbank():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
    }
    try:
        resp = requests.get(
            "https://api.lbkex.com/v2/ticker/24hr.json",
            headers=headers,
            timeout=15,
        )
        resp.raise_for_status()
        r = resp.json()
        out = {}
        for x in r.get("data", []):
            s = x.get("symbol", "")
            if s.endswith("_usdt"):
                t = x.get("ticker", {})
                if "latest" in t and "turnover" in t:
                    out[s[:-5].upper()] = (float(t["latest"]), float(t["turnover"]))
        return out
    except Exception as e:
        print("LBank error (non-JSON or blocked):", e)
        return {}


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
        print("Telegram status:", res.status_code)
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
else:
    print("No matching spread rows found.")
    send_
