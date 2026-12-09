
import os
import json
import urllib.request
import urllib.parse
import urllib.error

API_KEY = os.environ["ALPACA_API_KEY"]
API_SECRET = os.environ["ALPACA_API_SECRET"]

BASE_URL = "https://paper-api.alpaca.markets/v2"

symbols = ["AAPL", "NVDA", "TSLA", "SPY", "QQQ", "AMD"]

for underlying in symbols:

    print("\n" + "=" * 50)
    print("SOTTOSTANTE:", underlying)

    params = urllib.parse.urlencode({
        "underlying_symbols": underlying,
        "status": "active",
        "limit": 10
    })

    url = f"{BASE_URL}/options/contracts?{params}"

    request = urllib.request.Request(
        url,
        headers={
            "APCA-API-KEY-ID": API_KEY,
            "APCA-API-SECRET-KEY": API_SECRET,
            "Accept": "application/json"
        }
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read())

        contracts = data.get("option_contracts", [])

        print("Contratti trovati:", len(contracts))

        for contract in contracts[:5]:
            print("\nSimbolo:", contract.get("symbol"))
            print("Tipo:", contract.get("type"))
            print("Strike:", contract.get("strike_price"))
            print("Scadenza:", contract.get("expiration_date"))
            print("Open Interest:", contract.get("open_interest"))
            print("Data OI:", contract.get("open_interest_date"))

    except urllib.error.HTTPError as error:
        print("Errore HTTP:", error.code)
        print(error.read().decode())

    except Exception as error:
        print("Errore:", str(error))
