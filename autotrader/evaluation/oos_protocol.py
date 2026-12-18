"""Research-only validation primitives; no trading or market data access."""
import numpy as np

def walk_forward(n, train, test, holdout, gap=0):
    """Yield half-open train/test slices, never touching the final holdout."""
    if min(train, test, holdout) <= 0 or gap < 0 or n < train+gap+test+holdout:
        raise ValueError("invalid split")
    for start in range(train+gap, n-holdout-test+1, test):
        yield slice(start-gap-train, start-gap), slice(start, start+test)

def paired_sharpe_bootstrap(a, b, block=20, draws=2000, seed=42):
    """Circular block bootstrap of paired daily net excess returns.
    Zero-variance Sharpe is undefined; report valid draw count.
    """
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.ndim != 1 or a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("aligned finite one-dimensional returns required")
    n = len(a)
    if not 2 <= block <= n or draws < 1:
        raise ValueError("invalid bootstrap settings")
    rng = np.random.default_rng(seed)
    def sharpe(x):
        sd = x.std(ddof=1)
        return np.sqrt(252)*x.mean()/sd if sd > 0 else np.nan
    diffs = []
    for _ in range(draws):
        starts = rng.integers(n, size=(n+block-1)//block)
        idx = ((starts[:, None]+np.arange(block)) % n).ravel()[:n]
        diffs.append(sharpe(a[idx])-sharpe(b[idx]))
    valid = np.asarray(diffs)
    valid = valid[np.isfinite(valid)]
    return {"observed": float(sharpe(a)-sharpe(b)),
            "ci95": np.quantile(valid, [.025,.975]).tolist() if len(valid) else None,
            "valid_draws": len(valid), "draws": draws}
