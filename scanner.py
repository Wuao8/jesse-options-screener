
import os
import json
import time
import urllib.request
import urllib.parse
import urllib.error

from datetime import datetime, timedelta, timezone
from urllib.parse import quote

API_KEY = os.environ["ALPACA_API_KEY"]
API_SECRET = os.environ["ALPACA_API_SECRET"]

CONTRACTS_URL = "https://paper-api.alpaca.markets/v2/options/contracts"
SNAPSHOTS_URL = "https://data.alpaca.markets/v1beta1/options/snapshots"

FEED = "indicative"
MAX_SNAPSHOT_PAGES = 10

# Universo iniziale USA
UNDERLYINGS = [
    "AAPL", "MSFT", "NVDA", "AMZN",
    "TSLA", "META", "GOOGL", "AMD",
    "PLTR", "AVGO", "COIN",
    "SPY", "QQQ", "IWM", "DIA",
    "SPX", "XSP", "VIX"
]

HEADERS = {
    "APCA-API-KEY-ID": API_KEY,
    "APCA-API-SECRET-KEY": API_SECRET,
    "Accept": "application/json"
}


def get_json(url):
    for attempt in range(5):
        request = urllib.request.Request(url, headers=HEADERS)

        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                return json.loads(response.read())

        except urllib.error.HTTPError as error:
            message = error.read().decode(errors="replace")

            if error.code == 429 or error.code >= 500:
                time.sleep(2 ** attempt)
                continue

            raise RuntimeError(
                f"HTTP {error.code}: {message}"
            )

    raise RuntimeError("Troppi tentativi falliti")


def fetch_contracts(underlying, date_from, date_to):
    contracts = []
    page_token = None

    while True:
        params = {
            "underlying_symbols": underlying,
            "status": "active",
            "expiration_date_gte": date_from,
            "expiration_date_lte": date_to,
            "limit": 10000
        }

        if page_token:
            params["page_token"] = page_token

        url = CONTRACTS_URL + "?" + urllib.parse.urlencode(params)
        data = get_json(url)

        contracts.extend(data.get("option_contracts", []))

        page_token = (
            data.get("next_page_token")
            or data.get("page_token")
        )

        if not page_token:
            break

        time.sleep(0.15)

    return contracts


def fetch_snapshots(underlying):
    snapshots = {}
    page_token = None

    for page in range(MAX_SNAPSHOT_PAGES):
        params = {
            "feed": FEED,
            "limit": 1000
        }

        if page_token:
            params["page_token"] = page_token

        url = (
            SNAPSHOTS_URL + "/" + quote(underlying, safe="")
            + "?" + urllib.parse.urlencode(params)
        )

        data = get_json(url)

        snapshots.update(data.get("snapshots", {}))

        page_token = data.get("next_page_token")

        if not page_token:
            break

        time.sleep(0.15)

    return snapshots


def number(value):
    try:
        return float(value) if value is not None else None
    except (ValueError, TypeError):
        return None


def integer(value):
    try:
        return int(value) if value is not None else None
    except (ValueError, TypeError):
        return None


def build_option(contract, snapshot, today):
    iv = number(snapshot.get("impliedVolatility"))

    if iv is None or iv <= 0:
        return None

    quote_data = snapshot.get("latestQuote") or {}
    trade = snapshot.get("latestTrade") or {}
    daily = snapshot.get("dailyBar") or {}
    greeks = snapshot.get("greeks") or {}

    bid = number(quote_data.get("bp"))
    ask = number(quote_data.get("ap"))

    spread_pct = None

    if bid is not None and ask is not None and bid > 0 and ask >= bid:
        midpoint = (bid + ask) / 2

        if midpoint > 0:
            spread_pct = round(
                ((ask - bid) / midpoint) * 100, 2
            )

    expiration = contract.get("expiration_date")

    try:
        expiry_date = datetime.strptime(
            expiration, "%Y-%m-%d"
        ).date()

        days_to_expiry = (expiry_date - today).days

    except (ValueError, TypeError):
        days_to_expiry = None

    oi = integer(contract.get("open_interest"))
    oi_date = contract.get("open_interest_date")

    oi_age = None

    if oi_date:
        try:
            oi_age = (
                today - datetime.strptime(
                    oi_date, "%Y-%m-%d"
                ).date()
            ).days
        except ValueError:
            pass

    liquidity = "UNKNOWN"

    if spread_pct is not None:
        if spread_pct > 30:
            liquidity = "WIDE_SPREAD"
        else:
            liquidity = "NORMAL"

    return {
        "symbol": contract.get("symbol"),
        "underlying": contract.get("underlying_symbol"),
        "type": contract.get("type"),
        "strike": number(contract.get("strike_price")),
        "expiration": expiration,
        "days_to_expiry": days_to_expiry,

        "iv": round(iv, 6),
        "iv_percent": round(iv * 100, 2),

        "delta": number(greeks.get("delta")),
        "gamma": number(greeks.get("gamma")),
        "theta": number(greeks.get("theta")),
        "vega": number(greeks.get("vega")),
        "rho": number(greeks.get("rho")),

        "bid": bid,
        "ask": ask,
        "spread_percent": spread_pct,
        "liquidity": liquidity,

        "last_price": number(trade.get("p")),
        "last_trade_time": trade.get("t"),

        "volume": integer(daily.get("v")) or 0,
        "trade_count": integer(daily.get("n")) or 0,

        "open_interest": oi,
        "open_interest_date": oi_date,
        "open_interest_age_days": oi_age
    }


def main():
    today = datetime.now(timezone.utc).date()
    date_from = today.isoformat()
    date_to = (today + timedelta(days=365)).isoformat()

    all_options = []
    errors = []

    total_contracts = 0
    total_snapshots = 0

    print("\n====================================")
    print("       JESSE OPTIONS SCREENER")
    print("====================================")

    for underlying in UNDERLYINGS:

        print(f"\nScanning {underlying}...")

        try:
            contracts = fetch_contracts(
                underlying, date_from, date_to
            )

            total_contracts += len(contracts)

            contract_map = {
                c["symbol"]: c
                for c in contracts
                if c.get("symbol")
            }

            snapshots = fetch_snapshots(underlying)

            total_snapshots += len(snapshots)

            print("Contratti:", len(contracts))
            print("Snapshot:", len(snapshots))

            for symbol, snapshot in snapshots.items():

                contract = contract_map.get(symbol)

                if not contract:
                    continue

                option = build_option(
                    contract, snapshot, today
                )

                if option:
                    all_options.append(option)

        except Exception as error:
            print("ERRORE:", underlying, str(error))
            errors.append({
                "underlying": underlying,
                "error": str(error)
            })

        time.sleep(0.2)

    # IV più alta prima
    all_options.sort(
        key=lambda x: x["iv_percent"],
        reverse=True
    )

    # Classifica completa
    for rank, option in enumerate(all_options, start=1):
        option["rank"] = rank

    result = {
        "scanner": "JESSE OPTIONS",
        "market": "USA",
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "source": "Alpaca",
        "feed": FEED,

        "universe": UNDERLYINGS,

        "contracts_scanned": total_contracts,
        "snapshots_received": total_snapshots,
        "options_with_iv": len(all_options),

        "ranking": all_options,
        "errors": errors
    }

    with open("options.json", "w", encoding="utf-8") as file:
        json.dump(
            result,
            file,
            indent=2,
            ensure_ascii=False
        )

    print("\n====================================")
    print("       RISULTATO JESSE")
    print("====================================")

    print("Contratti:", total_contracts)
    print("Snapshot:", total_snapshots)
    print("Opzioni con IV:", len(all_options))

    print("\nTOP 15 IV:")

    for option in all_options[:15]:
        print(
            option["rank"],
            option["underlying"],
            option["type"],
            option["strike"],
            option["expiration"],
            str(option["iv_percent"]) + "%"
        )

    print("\nFile options.json creato!")

    if errors:
        print("Attenzione: alcuni sottostanti non sono stati acquisiti.")


if __name__ == "__main__":
    main()
