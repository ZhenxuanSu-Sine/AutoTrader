"""Research-only ETF data acquisition; no orders or adjusted execution prices."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

# Fixed illustrative universe, not a point-in-time exhaustive ETF universe.
SYMBOLS = ("510300", "510500", "518880", "511010", "513100")

def main():
    import akshare as ak
    import pandas as pd
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="20140101")
    parser.add_argument("--end", required=True)
    parser.add_argument("--output", default="data/market/etf_research")
    args = parser.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"source": "akshare.fund_etf_hist_em / Eastmoney",
                "version": ak.__version__, "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                "start": args.start, "end": args.end, "adjust": "",
                "universe": list(SYMBOLS), "files": {},
                "limitations": ["fixed survivor universe", "cash distributions not included",
                                "raw prices only; not total returns", "missing bars not filled"]}
    for symbol in SYMBOLS:
        try:
            frame = ak.fund_etf_hist_em(symbol=symbol, period="daily",
                                       start_date=args.start, end_date=args.end, adjust="")
            frame = frame.rename(columns={"日期":"timestamp","开盘":"open","最高":"high",
                                         "最低":"low","收盘":"close","成交量":"volume"})
            frame["symbol"] = symbol
            frame = frame[["timestamp","symbol","open","high","low","close","volume"]]
            frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="raise")
            frame = frame.sort_values("timestamp")
            if frame.empty or frame.timestamp.duplicated().any():
                raise ValueError("empty or duplicate dates")
            for col in ("open","high","low","close","volume"):
                frame[col] = pd.to_numeric(frame[col], errors="raise")
            if frame.isna().any().any() or (frame[["open","high","low","close"]] <= 0).any().any():
                raise ValueError("missing or nonpositive prices")
            payload = frame.to_csv(index=False).encode("utf-8")
            (out / (symbol + ".csv")).write_bytes(payload)
            manifest["files"][symbol] = {"rows":len(frame), "sha256":hashlib.sha256(payload).hexdigest(),
                                         "first":str(frame.timestamp.min()),"last":str(frame.timestamp.max())}
        except Exception as exc:
            manifest["files"][symbol] = {"error":str(exc)}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if any("error" in entry for entry in manifest["files"].values()):
        raise SystemExit("Incomplete dataset; inspect manifest")

if __name__ == "__main__":
    main()
