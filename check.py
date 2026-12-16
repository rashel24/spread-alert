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
    urls = [
        "https://api.lbkex.com/v2/ticker.do?symbol=all",
        "https://api.lbank.info/v2/ticker.do?symbol=all",
    ]
    for url in urls:
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            r = resp.json()
            data = r.get("data", []) if isinstance(r, dict) else r
            out = {}
            for x in data:
                s = str(x.get("symbol", "")).lower()
                if s.endswith("_usdt"):
                    t = x.get("ticker", x)
                    price = t.get("latest") or t.get("last")
                    vol = t.get("turnover") or t.get("vol") or 0
                    if price is not None:
                        out[s[:-5].upper()] = (float(price), float(vol))
            if out:
                return out
        except Exception as e:
            print(f"LBank error ({url}):", e)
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
    send_telegram(f"⚠️ Spread check ran. MEXC: {len(a)} pairs | LBank: {len(b)} pairs")
