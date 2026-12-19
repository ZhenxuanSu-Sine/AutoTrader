"""Validate downloaded raw ETF artifacts without network or trading."""
import argparse
import csv
import hashlib
import io
import json
import math
from datetime import date
from pathlib import Path

def verify(root):
    root = Path(root)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    universe = manifest["universe"]
    if not universe or len(set(universe)) != len(universe):
        raise ValueError("invalid universe")
    if set(universe) != set(manifest["files"]):
        raise ValueError("manifest universe mismatch")
    report = {}
    for symbol in universe:
        if len(symbol) != 6 or not symbol.isascii() or not symbol.isdigit():
            raise ValueError("invalid symbol")
        entry = manifest["files"][symbol]
        if "error" in entry:
            raise ValueError(f"{symbol}: failed acquisition")
        raw = (root / (symbol + ".csv")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError(f"{symbol}: checksum mismatch")
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
        if reader.fieldnames != ["timestamp","symbol","open","high","low","close","volume"]:
            raise ValueError(f"{symbol}: invalid schema")
        dates = []
        for row in reader:
            d = date.fromisoformat(row["timestamp"][:10])
            o,h,l,c,v = (float(row[k]) for k in ("open","high","low","close","volume"))
            if row["symbol"] != symbol or not all(map(math.isfinite,(o,h,l,c,v))):
                raise ValueError(f"{symbol}: invalid row")
            if not (0 < l <= min(o,c) <= max(o,c) <= h and v >= 0):
                raise ValueError(f"{symbol}: invalid OHLCV")
            if dates and d <= dates[-1]:
                raise ValueError(f"{symbol}: unordered or duplicate date")
            dates.append(d)
        if not dates or len(dates) != entry["rows"]:
            raise ValueError(f"{symbol}: row count mismatch")
        if str(dates[0]) != entry["first"][:10] or str(dates[-1]) != entry["last"][:10]:
            raise ValueError(f"{symbol}: coverage mismatch")
        report[symbol] = {"rows":len(dates),"first":str(dates[0]),"last":str(dates[-1]),"sha256":entry["sha256"]}
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory")
    args = parser.parse_args()
    print(json.dumps(verify(args.directory), indent=2))
