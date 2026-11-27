import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY") or os.getenv("API_KEY")

if not API_KEY:
    raise RuntimeError("ALPHA_VANTAGE_API_KEY is missing from your .env file.")

url = "https://www.alphavantage.co/query"
params = {
    "function": "ETF_PROFILE",
    "symbol": "VOO",
    "apikey": API_KEY
}

response = requests.get(url, params=params, timeout=30)
response.raise_for_status()
print(response.json())
