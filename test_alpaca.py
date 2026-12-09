
import os
import json
import urllib.request
import urllib.parse
import urllib.error

API_KEY = os.environ["ALPACA_API_KEY"]
API_SECRET = os.environ["ALPACA_API_SECRET"]

params = urllib.parse.urlencode({
    "feed": "indicative",
    "limit": 1000
})

url = (
    "https://data.alpaca.markets/"
    "v1beta1/options/snapshots/AAPL?"
    + params
)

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

    snapshots = data.get("snapshots", {})

    print("CONNESSIONE ALPACA: OK")
    print("Contratti ricevuti:", len(snapshots))

    for symbol, info in list(snapshots.items())[:15]:
        print("\n", symbol)
        print("IV:", info.get("impliedVolatility"))
        print("Greeks:", info.get("greeks"))
        print("Open Interest:", info.get("openInterest"))

except urllib.error.HTTPError as error:
    print("Errore HTTP:", error.code)
    print(error.read().decode())

except Exception as error:
    print("Errore:", str(error))
    raise
