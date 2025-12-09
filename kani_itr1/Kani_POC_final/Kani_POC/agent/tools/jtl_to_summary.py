import os
import pandas as pd


def _find_col(df, name_candidates):
    """Helper: find a column ignoring case."""
    cols = {c.lower(): c for c in df.columns}
    for cand in name_candidates:
        if cand.lower() in cols:
            return cols[cand.lower()]
    return None


def generate_summary_from_jtl(jtl_path: str, out_path: str) -> str:
    """
    Read a raw JTL file and create a JMeter-like Summary Report CSV.

    Expected JTL columns (case-insensitive):
      - timeStamp
      - elapsed
      - label
      - success (true/false or 1/0)  -> Error %
      - bytes                        -> Received KB/sec
      - sentBytes (optional)         -> Sent KB/sec
    """

    if not os.path.exists(jtl_path):
        raise FileNotFoundError(f"JTL file not found: {jtl_path}")

    df = pd.read_csv(jtl_path)

    ts_col = _find_col(df, ["timeStamp", "timestamp"])
    elapsed_col = _find_col(df, ["elapsed"])
    label_col = _find_col(df, ["label"])
    success_col = _find_col(df, ["success"])
    bytes_col = _find_col(df, ["bytes"])
    sent_bytes_col = _find_col(df, ["sentBytes", "sent_bytes"])

    if ts_col is None or elapsed_col is None or label_col is None:
        raise ValueError("JTL must contain at least timeStamp, elapsed, and label columns.")

    # numeric conversions
    df[ts_col] = pd.to_numeric(df[ts_col], errors="coerce")
    df[elapsed_col] = pd.to_numeric(df[elapsed_col], errors="coerce")
    if bytes_col is not None:
        df[bytes_col] = pd.to_numeric(df[bytes_col], errors="coerce")
    if sent_bytes_col is not None:
        df[sent_bytes_col] = pd.to_numeric(df[sent_bytes_col], errors="coerce")
    if success_col is not None:
        df[success_col] = df[success_col].astype(str).str.lower().isin(
            ["true", "1", "yes", "ok"]
        )

    def summarize_group(group) -> dict:
        samples = len(group)

        duration_sec = (group[ts_col].max() - group[ts_col].min()) / 1000.0
        if duration_sec <= 0:
            duration_sec = group[elapsed_col].sum() / 1000.0
        if duration_sec <= 0:
            duration_sec = 1.0

        avg = group[elapsed_col].mean()
        median = group[elapsed_col].median()
        p90 = group[elapsed_col].quantile(0.90)
        p95 = group[elapsed_col].quantile(0.95)
        p99 = group[elapsed_col].quantile(0.99)
        min_v = group[elapsed_col].min()
        max_v = group[elapsed_col].max()

        if success_col is not None:
            err_pct = 100.0 * (1.0 - group[success_col].mean())
        else:
            err_pct = 0.0

        throughput = samples / duration_sec

        if bytes_col is not None:
            total_bytes = group[bytes_col].sum()
            recv_kb_sec = (total_bytes / 1024.0) / duration_sec
        else:
            recv_kb_sec = 0.0

        if sent_bytes_col is not None:
            total_sent = group[sent_bytes_col].sum()
            sent_kb_sec = (total_sent / 1024.0) / duration_sec
        else:
            sent_kb_sec = 0.0

        return {
            "Label": str(group[label_col].iloc[0]),
            "# Samples": int(samples),
            "Average": float(avg),
            "Median": float(median),
            "90% Line": float(p90),
            "95% Line": float(p95),
            "99% Line": float(p99),
            "Min": float(min_v),
            "Max": float(max_v),
            "Error %": float(err_pct),
            "Throughput": float(throughput),
            "Received KB/sec": float(recv_kb_sec),
            "Sent KB/sec": float(sent_kb_sec),
        }

    rows = []
    for _, group in df.groupby(label_col):
        rows.append(summarize_group(group))

    total_group = df.copy()
    total_summary = summarize_group(total_group)
    total_summary["Label"] = "TOTAL"
    rows.append(total_summary)

    cols = [
        "Label",
        "# Samples",
        "Average",
        "Median",
        "90% Line",
        "95% Line",
        "99% Line",
        "Min",
        "Max",
        "Error %",
        "Throughput",
        "Received KB/sec",
        "Sent KB/sec",
    ]

    summary_df = pd.DataFrame(rows, columns=cols)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    summary_df.to_csv(out_path, index=False)

    return out_path
