import os
import time
import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
}

MIN_SPREAD = 5.0        # সর্বনিম্ন স্প্রেড (%)
MAX_SPREAD = 1000.0     # সর্বোচ্চ স্প্রেড (%)
MIN_VOLUME = 1000.0     # Biconomy মিনিমাম 24h ভলিউম (USDT)
MIN_LIQUIDITY = 5000.0  # Uniswap পুলে মিনিমাম লিকুইডিটি (USD) — ভুয়া/ডেড পুল বাদ দিতে
MAX_TOKENS_CHECK = 80   # এক রানে সর্বোচ্চ কতগুলো টোকেন (বেশি ভলিউমওয়ালা) DEX-এ চেক করবে


def fetch_json(url, timeout=15):
    resp = requests.get(url, headers=HEADERS, timeout=timeout)
    resp.raise_for_status()
    return resp.json()


def get_biconomy():
    out = {}
    urls = [
        "https://api.biconomy.com/api/v3/tickers",
        "https://api.biconomy.com/api/v1/tickers",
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


def get_uniswap_price_auto(symbol):
    """
    DexScreener API দিয়ে অটোমেটিক Ethereum / Uniswap পুল খুঁজে বের করে
    এবং সবচেয়ে বেশি লিকুইডিটি থাকা পুলের প্রাইস, লিকুইডিটি ও কন্ট্রাক্ট রিটার্ন করে।
    """
    try:
        url = f"https://api.dexscreener.com/latest/dex/search?q={symbol}"
        r = fetch_json(url, timeout=10)
        pairs = r.get("pairs") or []

        best_pair = None
        best_liq = 0.0

        for p in pairs:
            chain = str(p.get("chainId", "")).lower()
            dex = str(p.get("dexId", "")).lower()
            base_sym = str(p.get("baseToken", {}).get("symbol", "")).upper()

            # শুধুমাত্র Ethereum নেটওয়ার্ক, Uniswap DEX এবং হুবহু একই সিম্বল
            if chain == "ethereum" and "uniswap" in dex and base_sym == symbol.upper():
                liq = float(p.get("liquidity", {}).get("usd") or 0)
                price = float(p.get("priceUsd") or 0)
                if price > 0 and liq >= MIN_LIQUIDITY and liq > best_liq:
                    best_liq = liq
                    best_pair = p

        if best_pair:
            return (
                float(best_pair["priceUsd"]),
                best_liq,
                best_pair.get("baseToken", {}).get("address", ""),
            )
    except Exception as e:
        print(f"DEX lookup error ({symbol}):", e)
    return None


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


# ১. Biconomy থেকে সব USDT পেয়ার আনা
biconomy_data = get_biconomy()
print(f"Biconomy total USDT pairs: {len(biconomy_data)}")

# ২. মিনিমাম ভলিউম ফিল্টার করে সবচেয়ে বেশি ভলিউমওয়ালা টোকেনগুলো আগে নেওয়া
filtered_bic = sorted(
    [(sym, p, v) for sym, (p, v) in biconomy_data.items() if p > 0 and v >= MIN_VOLUME],
    key=lambda x: x[2],
    reverse=True,
)[:MAX_TOKENS_CHECK]

print(f"Checking top {len(filtered_bic)} Biconomy tokens on Uniswap...")

alerts = []
for sym, p_bic, v_bic in filtered_bic:
    dex_info = get_uniswap_price_auto(sym)
    if not dex_info:
        continue

    p_uni, liq_uni, contract = dex_info
    low_price = min(p_bic, p_uni)
    high_price = max(p_bic, p_uni)
    spread = ((high_price - low_price) / low_price) * 100

    if MIN_SPREAD <= spread <= MAX_SPREAD:
        low_ex = "Biconomy" if p_bic < p_uni else "Uniswap"
        high_ex = "Uniswap" if p_bic < p_uni else "Biconomy"
        alerts.append((spread, sym, low_ex, low_price, high_ex, high_price, liq_uni, contract))

    # API রেট-লিমিট এড়াতে সামান্য বিরতি
    time.sleep(0.25)

alerts.sort(reverse=True)

if alerts:
    lines = []
    for sp, sym, low_ex, lp, high_ex, hp, liq, addr in alerts:
        short_addr = f"{addr[:6]}...{addr[-4:]}" if len(addr) > 10 else addr
        lines.append(
            f"{sym}: {low_ex} (${lp:.6g}) -> {high_ex} (${hp:.6g}) | {sp:.2f}%\n"
            f"   Liq: ${liq:,.0f} | CA: {short_addr}"
        )
    msg = f"🔄 Biconomy vs Uniswap ({MIN_SPREAD:.0f}%-{MAX_SPREAD:.0f}%)\nChecked: {len(filtered_bic)} tokens\n\n" + "\n\n".join(lines)
    print(msg)
    send_telegram(msg)
else:
    print(f"No spreads found between {MIN_SPREAD}% and {MAX_SPREAD}%.")
