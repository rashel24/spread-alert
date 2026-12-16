import os
import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
}

MIN_SPREAD = 5.0
MAX_SPREAD = 1000.0
MIN_VOLUME = 500.0


def fetch_json(url, params=None, timeout=15):
    resp = requests.get(url, headers=HEADERS, params=params, timeout=timeout)
    resp.raise_for_status()
    return resp.json()


def get_mexc():
    out = {}
    try:
        r = fetch_json("https://api.mexc.com/api/v3/ticker/24hr")
        for x in r:
            s = str(x.get("symbol", "")).upper()
            if s.endswith("USDT"):
                price = x.get("lastPrice")
                vol = x.get("quoteVolume") or 0
                if price:
                    out[s[:-4]] = (float(price), float(vol))
    except Exception as e:
        print("MEXC error:", e)
    return out


def get_lbank():
    out = {}
    urls = [
        "https://api.lbkex.com/v2/ticker.do?symbol=all",
        "https://api.lbank.info/v2/ticker.do?symbol=all",
    ]
    for url in urls:
        try:
            r = fetch_json(url)
            data = r.get("data", []) if isinstance(r, dict) else r
            for x in data:
                s = str(x.get("symbol", "")).lower()
                if s.endswith("_usdt"):
                    t = x.get("ticker", x)
                    price = t.get("latest") or t.get("last")
                    vol = t.get("turnover") or t.get("vol") or 0
                    if price:
                        out[s[:-5].upper()] = (float(price), float(vol))
            if out:
                break
        except Exception as e:
            print(f"LBank error ({url}):", e)
    return out


def get_biconomy():
    out = {}
    urls = [
        "https://api.biconomy.com/api/v1/tickers",
        "https://www.biconomy.com/api/v1/tickers",
    ]
    for url in urls:
        try:
            r = fetch_json(url)
            items = r.get("data", r) if isinstance(r, dict) else r
            if isinstance(r, dict) and "ticker" in r:
                items = r["ticker"]
            if isinstance(items, list):
                for x in items:
                    s = str(x.get("symbol", x.get("pair", ""))).upper().replace("-", "").replace("_", "")
                    if s.endswith("USDT"):
                        price = x.get("last") or x.get("lastPrice") or x.get("close")
                        vol = x.get("vol") or x.get("quoteVolume") or x.get("volume") or 0
                        if price:
                            out[s[:-4]] = (float(price), float(vol))
            elif isinstance(items, dict):
                for pair, x in items.items():
                    s = str(pair).upper().replace("-", "").replace("_", "")
                    if s.endswith("USDT") and isinstance(x, dict):
                        price = x.get("last") or x.get("lastPrice") or x.get("close")
                        vol = x.get("vol") or x.get("quoteVolume") or x.get("volume") or 0
                        if price:
                            out[s[:-4]] = (float(price), float(vol))
            if out:
                break
        except Exception as e:
            print(f"Biconomy error ({url}):", e)
    return out


def get_dextrade():
    out = {}
    try:
        r = fetch_json("https://api.dex-trade.com/v1/public/tickers")
        items = r.get("data", r) if isinstance(r, dict) else r
        if isinstance(items, list):
            for x in items:
                s = str(x.get("pair", x.get("symbol", ""))).upper().replace("-", "").replace("_", "")
                if s.endswith("USDT"):
                    price = x.get("last") or x.get("lastPrice")
                    vol = x.get("volumeQuote") or x.get("volume24h") or x.get("vol") or 0
                    if price:
                        out[s[:-4]] = (float(price), float(vol))
    except Exception as e:
        print("Dex-Trade error:", e)
    return out


def get_xt():
    out = {}
    urls = [
        "https://sapi.xt.com/v4/public/ticker/24h",
        "https://api.xt.com/data/api/v1/getTickers",
    ]
    for url in urls:
        try:
            r = fetch_json(url)
            items = r.get("result", r.get("data", r)) if isinstance(r, dict) else r
            if isinstance(items, list):
                for x in items:
                    s = str(x.get("s", x.get("symbol", ""))).upper().replace("_", "")
                    if s.endswith("USDT"):
                        price = x.get("c") or x.get("p") or x.get("lastPrice") or x.get("last")
                        vol = x.get("v") or x.get("q") or x.get("quoteVolume") or x.get("volume") or 0
                        if price:
                            out[s[:-4]] = (float(price), float(vol))
            if out:
                break
        except Exception as e:
            print(f"XT error ({url}):", e)
    return out


def send_telegram(text):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("Telegram credentials not found in env.")
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    for i in range(0, len(text), 3800):
        chunk = text[i:i + 3800]
        try:
            res = requests.post(url, json={"chat_id": chat_id, "text": chunk}, timeout=15)
            print("Telegram status:", res.status_code)
            if res.status_code != 200:
                print("Telegram send failed:", res.text)
        except Exception as e:
            print("Telegram error:", e)


exchanges = {
    "MEXC": get_mexc(),
    "LBank": get_lbank(),
    "Biconomy": get_biconomy(),
    "Dex-Trade": get_dextrade(),
    "XT": get_xt(),
}

summary_counts = []
for name, data in exchanges.items():
    line = f"{name}: {len(data)}"
    print(line)
    summary_counts.append(line)

ex_names = list(exchanges.keys())
alerts = []

for i in range(len(ex_names)):
    for j in range(i + 1, len(ex_names)):
        ex1, ex2 = ex_names[i], ex_names[j]
        d1, d2 = exchanges[ex1], exchanges[ex2]
        for sym in d1.keys() & d2.keys():
            p1, v1 = d1[sym]
            p2, v2 = d2[sym]
            if p1 <= 0 or p2 <= 0 or v1 < MIN_VOLUME or v2 < MIN_VOLUME:
                continue

            low_price = min(p1, p2)
            high_price = max(p1, p2)
            spread = ((high_price - low_price) / low_price) * 100

            if MIN_SPREAD <= spread <= MAX_SPREAD:
                low_ex = ex1 if p1 < p2 else ex2
                high_ex = ex2 if p1 < p2 else ex1
                alerts.append((spread, sym, low_ex, low_price, high_ex, high_price))

alerts.sort(reverse=True)

header = "📊 Spread Alerts (5% - 1000%)\n" + " | ".join(summary_counts) + f"\nTotal found: {len(alerts)}\n\n"

if alerts:
    lines = [
        f"{sym}: {low_ex} ({lp}) -> {high_ex} ({hp}) | {sp:.2f}%"
        for sp, sym, low_ex, lp, high_ex, hp in alerts
    ]
    msg = header + "\n".join(lines)
    print(msg)
    send_telegram(msg)
else:
    msg = header + f"No spreads found between {MIN_SPREAD:.0f}% and {MAX_SPREAD:.0f}%."
    print(msg)
    send_telegram(msg)
