import pandas as pd
import numpy as np
import time
import requests
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

# --- Configuration ---
# Update these with your real API keys
BYBIT_API_KEY = "HstRsIFThltZ3iZrYz"
BYBIT_API_SECRET = "ECLgjkzaoS5tsQH1SYW8iFk1lfAHPndQO3ke"
POLYGON_API_KEY = "8OQqasv0vsOX7Arifo1plomzcp17vuq1"

CRYPTO_TICKERS_FILE = "crypto_bybit.txt"
STOCK_TICKERS_FILE = "stock_us.txt"

# Timeframes
CRYPTO_TF_MAP = {
    '30m': '30',
    '1h': '60',
    '4h': '240',
    '1d': 'D',
    '1w': 'W'
}

STOCK_TF_MAP = {
    '1h': (1, 'hour'),
    '4h': (4, 'hour'),
    '1d': (1, 'day'),
    '1w': (1, 'week')
}

CANDLE_COUNT = 400 
TOLERANCE = 0.07 
CONCURRENCY_LIMIT = 20 

# Pattern Definitions (B, C, D ratios)
PATTERNS = {
    "Gartley": (0.618, 0.618, 0.382, 0.886, 0.786, 0.786),
    "Bat": (0.382, 0.500, 0.382, 0.886, 0.886, 0.886),
    "Butterfly": (0.786, 0.786, 0.382, 0.886, 1.272, 1.618),
    "Crab": (0.382, 0.618, 0.382, 0.886, 1.618, 1.618),
    "Deep Crab": (0.886, 0.886, 0.382, 0.886, 1.618, 1.618),
    "Shark": (1.13, 1.618, 1.618, 2.24, 0.886, 1.13),
    "Cypher": (0.382, 0.618, 1.272, 1.414, 0.786, 0.786)
}

# --- ZigZag Implementation ---
def get_zigzag(df, min_pct=0.03):
    if df is None or len(df) < 20: return []
    highs, lows, closes = df['high'].values, df['low'].values, df['close'].values
    peaks_troughs = []
    curr_val, curr_idx, curr_type = closes[0], 0, None
    
    for i in range(1, len(closes)):
        if curr_type == 'low' or curr_type is None:
            if highs[i] > curr_val * (1 + min_pct):
                if curr_type: peaks_troughs.append({'idx': curr_idx, 'price': curr_val, 'type': 'low'})
                curr_val, curr_idx, curr_type = highs[i], i, 'high'
            elif lows[i] < curr_val: curr_val, curr_idx = lows[i], i
        elif curr_type == 'high':
            if lows[i] < curr_val * (1 - min_pct):
                peaks_troughs.append({'idx': curr_idx, 'price': curr_val, 'type': 'high'})
                curr_val, curr_idx, curr_type = lows[i], i, 'low'
            elif highs[i] > curr_val: curr_val, curr_idx = highs[i], i
    if curr_type: peaks_troughs.append({'idx': curr_idx, 'price': curr_val, 'type': curr_type})
    return peaks_troughs

# --- Harmonic Detection ---
def check_harmonics(pts):
    if len(pts) < 5: return []
    results = []
    for i in range(len(pts) - 4):
        p = pts[i:i+5]
        X, A, B, C, D = p[0]['price'], p[1]['price'], p[2]['price'], p[3]['price'], p[4]['price']
        XA, AB, BC, AD = abs(A - X), abs(B - A), abs(C - B), abs(D - A)
        if XA == 0 or AB == 0 or BC == 0: continue
        
        b_ratio, c_ratio, d_ratio = AB / XA, BC / AB, AD / XA
        
        for name, (min_B, max_B, min_C, max_C, min_D, max_D) in PATTERNS.items():
            if not (min_B - TOLERANCE <= b_ratio <= max_B + TOLERANCE): continue
            
            # Special logic for Cypher
            if name == "Cypher":
                c_ratio_cypher = abs(C - X) / XA
                XC = abs(C - X)
                if XC == 0: continue
                d_ratio_cypher = abs(D - C) / XC
                if not (min_C - TOLERANCE <= c_ratio_cypher <= max_C + TOLERANCE): continue
                if not (0.786 - TOLERANCE <= d_ratio_cypher <= 0.786 + TOLERANCE): continue
            else:
                if not (min_C - TOLERANCE <= c_ratio <= max_C + TOLERANCE): continue
                if not (min_D - TOLERANCE <= d_ratio <= max_D + TOLERANCE): continue

            # Determine direction: D is a trough -> Bullish (Buy), D is a peak -> Bearish (Sell)
            pt_type = p[4]['type']
            results.append({
                "pattern": name,
                "type": "Bullish" if pt_type == 'low' else "Bearish",
                "last_idx": p[4]['idx'],
                "A": A, "D": D
            })
    return results

# --- Data Fetching ---
def fetch_bybit_ohlcv(symbol, interval):
    url = f"https://api.bybit.com/v5/market/kline?category=linear&symbol={symbol}&interval={interval}&limit={CANDLE_COUNT}"
    try:
        resp = requests.get(url, timeout=10)
        data = resp.json()
        if data.get('retCode') == 0:
            df = pd.DataFrame(data['result']['list'], columns=['time', 'open', 'high', 'low', 'close', 'volume', 'turnover'])
            df = df.iloc[::-1].reset_index(drop=True)
            df[['open', 'high', 'low', 'close']] = df[['open', 'high', 'low', 'close']].apply(pd.to_numeric)
            return df
    except: pass
    return None

def fetch_polygon_ohlcv(symbol, multiplier, timespan):
    end = datetime.now()
    start = end - timedelta(days=700)
    url = f"https://api.polygon.io/v2/aggs/ticker/{symbol}/range/{multiplier}/{timespan}/{start.strftime('%Y-%m-%d')}/{end.strftime('%Y-%m-%d')}?adjusted=true&sort=asc&limit=1000&apiKey={POLYGON_API_KEY}"
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code == 429: time.sleep(1); return fetch_polygon_ohlcv(symbol, multiplier, timespan)
        data = resp.json()
        if 'results' in data:
            df = pd.DataFrame(data['results']).rename(columns={'o': 'open', 'h': 'high', 'l': 'low', 'c': 'close', 't': 'time'})
            return df.tail(CANDLE_COUNT).reset_index(drop=True)
    except: pass
    return None

def process_task(task):
    symbol, tf_label, market_type = task
    df = fetch_bybit_ohlcv(symbol, CRYPTO_TF_MAP[tf_label]) if market_type == 'crypto' else fetch_polygon_ohlcv(symbol, *STOCK_TF_MAP[tf_label])
    
    INVALID_MARGIN = 0.002 # 0.2% marginesu na przebicie punktu D

    if df is not None and not df.empty:
        pts = get_zigzag(df)
        patterns = check_harmonics(pts)
        if patterns:
            last_candle_idx = len(df) - 1
            for res in patterns:
                d_idx = res['last_idx']
                ad_move = abs(res['A'] - res['D'])
                tp_level = 0.382 * ad_move
                
                # Analizujemy ceny od punktu D do końca danych
                post_d_data = df.iloc[d_idx:]
                is_exhausted = False
                is_invalid = False
                
                if res['type'] == "Bullish": # Oczekujemy wzrostu
                    target_price = res['D'] + tp_level
                    # Sprawdzamy czy cena przebiła punkt D (Invalidation)
                    if any(post_d_data['low'] < res['D'] * (1 - INVALID_MARGIN)):
                        is_invalid = True
                    # Sprawdzamy czy cena osiągnęła cel (Exhaustion)
                    elif any(post_d_data['high'] > target_price):
                        is_exhausted = True
                else: # Bearish - oczekujemy spadku
                    target_price = res['D'] - tp_level
                    # Sprawdzamy czy cena przebiła punkt D (Invalidation)
                    if any(post_d_data['high'] > res['D'] * (1 + INVALID_MARGIN)):
                        is_invalid = True
                    # Sprawdzamy czy cena osiągnęła cel (Exhaustion)
                    elif any(post_d_data['low'] < target_price):
                        is_exhausted = True
                
                if not is_exhausted and not is_invalid:
                    msg = f"[{market_type.upper()}] {symbol} {tf_label}: {res['type']} {res['pattern']}"
                    print(msg)
                    return msg
    return None

def run_scanner():
    print("--- Harmonic Pattern Scanner ---")
    print("1. Crypto only | 2. Stocks only | 3. Both")
    choice = input("Select (1/2/3): ").strip()
    crypto_tickers = [l.strip() for l in open(CRYPTO_TICKERS_FILE)] if choice in ['1', '3'] else []
    stock_tickers = [l.strip() for l in open(STOCK_TICKERS_FILE)] if choice in ['2', '3'] else []

    tasks = []
    for s in crypto_tickers:
        for tf in CRYPTO_TF_MAP: tasks.append((s, tf, 'crypto'))
    for s in stock_tickers:
        for tf in STOCK_TF_MAP: tasks.append((s, tf, 'stock'))

    print(f"Scanning {len(tasks)} items...")
    with ThreadPoolExecutor(max_workers=CONCURRENCY_LIMIT) as executor:
        list(as_completed([executor.submit(process_task, t) for t in tasks]))
    print("\n--- DONE ---")

if __name__ == "__main__":
    run_scanner()
