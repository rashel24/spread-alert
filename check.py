import requests

def mexc():
    r = requests.get("https://api.mexc.com/api/v3/ticker/24hr", timeout=30).json()
    out = {}
    for x in r:
        s = x["symbol"]
        if s.endswith("USDT"):
            out[s[:-4]] = (float(x["lastPrice"]), float(x["quoteVolume"]))
    return out

def lbank():
    r = requests.get("https://api.lbkex.com/v2/ticker/24hr.do?symbol=all", timeout=30).json()
    out = {}
    for x in r["data"]:
        s = x["symbol"]
        if s.endswith("_usdt"):
            t = x["ticker"]
            out[s[:-5].upper()] = (float(t["latest"]), float(t["turnover"]))
    return out

a, b = mexc(), lbank()
print("MEXC pairs:", len(a), "| LBank pairs:", len(b))

rows = []
for k in a.keys() & b.keys():
    pa, va = a[k]
    pb, vb = b[k]
    if pa > 0 and pb > 0 and va > 500 and vb > 500:
        rows.append((abs(pa - pb) / min(pa, pb) * 100, k, pa, pb))

rows.sort(reverse=True)
for sp, k, pa, pb in rows[:10]:
    print(f"{k}: MEXC {pa} | LBank {pb} | spread {sp:.2f}%")
