"""
10 Example Forex Signals (mixed BUY / SELL)
Run:  python examples.py
"""
from __future__ import annotations

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

import storage
from main import process_signal

EXAMPLES = [
    # 1 - EURUSD BUY
    dict(pair="EURUSD", direction="BUY",  entry="1.0845",         sl="1.0815", tp1="1.0870", tp2="1.0890", tp3="1.0920"),
    # 2 - GBPUSD SELL (range entry)
    dict(pair="GBPUSD", direction="SELL", entry="1.2710-1.2720",  sl="1.2760", tp1="1.2680", tp2="1.2650", tp3="1.2620"),
    # 3 - USDJPY BUY
    dict(pair="USDJPY", direction="BUY",  entry="150.200",        sl="149.800", tp1="150.600", tp2="151.000", tp3="151.500"),
    # 4 - AUDUSD SELL
    dict(pair="AUDUSD", direction="SELL", entry="0.6520",         sl="0.6560", tp1="0.6490", tp2="0.6460", tp3="0.6420"),
    # 5 - USDCAD BUY
    dict(pair="USDCAD", direction="BUY",  entry="1.3580",         sl="1.3540", tp1="1.3620", tp2="1.3660", tp3="1.3710"),
    # 6 - USDCHF SELL
    dict(pair="USDCHF", direction="SELL", entry="0.8820",         sl="0.8860", tp1="0.8790", tp2="0.8760", tp3="0.8720"),
    # 7 - EURUSD SELL (range entry)
    dict(pair="EURUSD", direction="SELL", entry="1.0910-1.0920",  sl="1.0950", tp1="1.0880", tp2="1.0850", tp3="1.0810"),
    # 8 - GBPUSD BUY
    dict(pair="GBPUSD", direction="BUY",  entry="1.2640",         sl="1.2600", tp1="1.2680", tp2="1.2720", tp3="1.2770"),
    # 9 - USDJPY SELL
    dict(pair="USDJPY", direction="SELL", entry="152.500",        sl="153.000", tp1="152.000", tp2="151.500", tp3="150.800"),
    # 10 - AUDUSD BUY (range entry)
    dict(pair="AUDUSD", direction="BUY",  entry="0.6480-0.6490",  sl="0.6450", tp1="0.6520", tp2="0.6550", tp3="0.6590"),
]


async def run_examples():
    storage.init_db()
    for i, sig in enumerate(EXAMPLES, 1):
        print(f"\n{'='*40}")
        print(f"Example {i}: {sig['pair']} {sig['direction']}")
        print(f"{'='*40}")
        ok = await process_signal(**sig)
        status = "SENT" if ok else "BLOCKED / FAILED"
        print(f"Result: {status}")


if __name__ == "__main__":
    # Set cooldown to 0 so all examples process without waiting
    import config
    config.PAIR_COOLDOWN_MINUTES = 0
    config.DUPLICATE_WINDOW_MINUTES = 0
    config.MAX_SIGNALS_PER_DAY = 100

    asyncio.run(run_examples())
