"""Record live quotes and trades from Binance's public data stream.

No account or API key is needed, and no orders are ever sent.

    python data/record.py trial --minutes 2
    python data/record.py A --minutes 120
"""

import argparse
import asyncio
import csv
import ctypes
import json
import sys
import time
from pathlib import Path

import websockets

MARKETS = ["btcusdt", "ethusdt", "solusdt"]
STREAMS = [f"{m}@{kind}" for m in MARKETS for kind in ("bookTicker", "aggTrade")]
URL = "wss://data-stream.binance.vision/stream?streams=" + "/".join(STREAMS)
RAW_DIR = Path(__file__).parent / "raw"

SILENCE_LIMIT = 5.0  # seconds without any message before we assume the line is dead
COLUMNS = [
    "recv_time", "event", "market",
    "bid", "bid_size", "ask", "ask_size",                    # filled for quotes
    "price", "size", "buyer_is_maker", "trade_id", "trade_time",  # filled for trades
]

# bookTicker carries no timestamp, so everything is ordered by the time we received it.
# Counting from one start point keeps the times increasing even if Windows adjusts the clock.
_CLOCK_START = time.time() - time.perf_counter()


def now():
    return _CLOCK_START + time.perf_counter()


def to_row(received, message):
    """Turn one Binance message into one CSV row."""
    stream, d = message["stream"], message["data"]
    market, kind = stream.split("@")
    if kind == "bookTicker":
        return [f"{received:.4f}", "quote", market, d["b"], d["B"], d["a"], d["A"], "", "", "", "", ""]
    return [f"{received:.4f}", "trade", market, "", "", "", "",
            d["p"], d["q"], int(d["m"]), d["a"], d["T"] / 1000]


def marker(moment, event):
    return [f"{moment:.4f}", event] + [""] * (len(COLUMNS) - 2)


async def record(writer, seconds):
    """Write messages until the time is up, reconnecting whenever the line drops."""
    end = now() + seconds
    last_message = now()
    messages = gaps = 0
    in_gap = False

    while now() < end:
        try:
            async with websockets.connect(URL, open_timeout=10) as socket:
                while now() < end:
                    text = await asyncio.wait_for(socket.recv(), SILENCE_LIMIT)
                    received = now()
                    if in_gap:
                        writer.writerow(marker(received, "reconnect"))
                        in_gap = False
                    writer.writerow(to_row(received, json.loads(text)))
                    last_message = received
                    messages += 1
        except (OSError, asyncio.TimeoutError, websockets.WebSocketException) as error:
            if not in_gap:
                writer.writerow(marker(last_message, "disconnect"))
                in_gap = True
                gaps += 1
            print(f"connection lost ({type(error).__name__}), reconnecting", flush=True)
            await asyncio.sleep(1)
    return messages, gaps


def keep_windows_awake():
    """Ask Windows not to sleep while this program runs (closing the lid still sleeps)."""
    if sys.platform == "win32":
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", help="name of the recording, e.g. trial, A, B or C")
    parser.add_argument("--minutes", type=float, default=120)
    args = parser.parse_args()

    RAW_DIR.mkdir(exist_ok=True)
    final = RAW_DIR / f"{args.session}.csv"
    partial = RAW_DIR / f"{args.session}.partial.csv"
    if final.exists() or partial.exists():
        sys.exit(f"{final.name} or {partial.name} already exists, refusing to overwrite it")

    keep_windows_awake()
    started = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(partial, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        messages, gaps = asyncio.run(record(writer, args.minutes * 60))
    partial.rename(final)  # the final name only ever belongs to a finished recording

    size = final.stat().st_size / 1e6
    print(f"{final.name}: finished, {started} to {time.strftime('%H:%M:%S')}, "
          f"{messages} messages, {gaps} gaps, {size:.0f} MB")


if __name__ == "__main__":
    main()
