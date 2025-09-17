# Crypto Price Tracker

A small Python command-line tool I built to check live crypto prices (Bitcoin, Ethereum, Solana, etc.) using the CoinGecko API.  
It can run once for a quick lookup or keep watching prices and alert you when they go above/below a value you set.  
It also logs everything into a CSV file so you can check history or calculate moving averages later.  

---

## Features
- Get real-time prices for BTC, ETH, SOL and other popular coins  
- Choose your currency (USD, GBP, EUR, INR, etc.)  
- Run once or keep watching prices every few seconds  
- Set alerts for “above” or “below” price levels  
- Save prices to a CSV file for history  
- Show moving averages from the log  

---

## How to run it

### 1. Clone the repo and install requirements
```bash
git clone https://github.com/HewadRustomCS/crypto_price_tracker.py.git
cd crypto_price_tracker.py
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install requests


# Quick one-time check
python crypto_price_tracker.py --once

# Watch every 30 seconds and set alerts
python crypto_price_tracker.py --watch 30 --alert-below btc:60000 --alert-above eth:4000

# Use GBP instead of USD and include Solana
python crypto_price_tracker.py --coins btc,eth,sol --vs gbp --once

# Show moving average from last 50 logged prices
python crypto_price_tracker.py --ma 50 --once

~/.crypto_tracker/prices.csv

timestamp, symbol, vs, price

Why I built it

I wanted a simple way to check crypto prices from the terminal without opening a browser.
Adding logging and alerts makes it a bit more useful for tracking trends or testing simple strategies.
