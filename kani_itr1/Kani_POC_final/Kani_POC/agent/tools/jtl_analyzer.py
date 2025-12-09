import pandas as pd

def parse_summary_report(path: str) -> dict:
    """
    Parse JMeter Summary Report CSV with columns:
    Label,# Samples,Average,Median,90% Line,95% Line,99% Line,
    Min,Max,Error %,Throughput,Received KB/sec,Sent KB/sec
    """

    df = pd.read_csv(path)
    df.columns = [c.strip() for c in df.columns]

    if "Error %" in df.columns:
        df["Error %"] = (
            df["Error %"]
            .astype(str)
            .str.replace("%", "", regex=False)
        )
        df["Error %"] = pd.to_numeric(df["Error %"], errors="coerce")

    numeric_cols = [
        "# Samples", "Average", "Median", "90% Line", "95% Line", "99% Line",
        "Min", "Max", "Error %", "Throughput",
        "Received KB/sec", "Sent KB/sec",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    total_row = None
    if "Label" in df.columns:
        mask = df["Label"].astype(str).str.upper() == "TOTAL"
        if mask.any():
            total_row = df[mask].iloc[0]
            df_labels = df[~mask].copy()
        else:
            df_labels = df.copy()
    else:
        df_labels = df.copy()

    metrics = {}

    if total_row is not None:
        metrics["overall"] = {
            "total_samples": int(total_row.get("# Samples", df_labels["# Samples"].sum())),
            "average": float(total_row.get("Average", df_labels["Average"].mean())),
            "median": float(total_row.get("Median", df_labels["Median"].mean())),
            "p90": float(total_row.get("90% Line", df_labels["90% Line"].mean())),
            "p95": float(total_row.get("95% Line", df_labels["95% Line"].mean())),
            "p99": float(total_row.get("99% Line", df_labels["99% Line"].mean())),
            "min": float(total_row.get("Min", df_labels["Min"].min())),
            "max": float(total_row.get("Max", df_labels["Max"].max())),
            "error_percent": float(total_row.get("Error %", df_labels["Error %"].mean())),
            "throughput": float(total_row.get("Throughput", df_labels["Throughput"].sum())),
            "received_kb_sec": float(total_row.get("Received KB/sec", df_labels["Received KB/sec"].sum())),
            "sent_kb_sec": float(total_row.get("Sent KB/sec", df_labels["Sent KB/sec"].sum())),
        }
    else:
        metrics["overall"] = {
            "total_samples": int(df_labels["# Samples"].sum()),
            "average": float(df_labels["Average"].mean()),
            "median": float(df_labels["Median"].mean()),
            "p90": float(df_labels["90% Line"].mean()),
            "p95": float(df_labels["95% Line"].mean()),
            "p99": float(df_labels["99% Line"].mean()),
            "min": float(df_labels["Min"].min()),
            "max": float(df_labels["Max"].max()),
            "error_percent": float(df_labels["Error %"].mean()),
            "throughput": float(df_labels["Throughput"].sum()),
            "received_kb_sec": float(df_labels["Received KB/sec"].sum()),
            "sent_kb_sec": float(df_labels["Sent KB/sec"].sum()),
        }

    label_metrics = []
    for _, row in df_labels.iterrows():
        label_metrics.append({
            "label": row.get("Label"),
            "samples": int(row.get("# Samples", 0)),
            "average": float(row.get("Average", 0)),
            "median": float(row.get("Median", 0)),
            "p90": float(row.get("90% Line", 0)),
            "p95": float(row.get("95% Line", 0)),
            "p99": float(row.get("99% Line", 0)),
            "min": float(row.get("Min", 0)),
            "max": float(row.get("Max", 0)),
            "error_percent": float(row.get("Error %", 0)),
            "throughput": float(row.get("Throughput", 0)),
            "received_kb_sec": float(row.get("Received KB/sec", 0)),
            "sent_kb_sec": float(row.get("Sent KB/sec", 0)),
        })

    metrics["labels"] = label_metrics

    metrics["slowest_by_p95"] = sorted(
        label_metrics, key=lambda x: x["p95"], reverse=True
    )[:5]

    metrics["highest_error_labels"] = sorted(
        [m for m in label_metrics if m["error_percent"] > 0],
        key=lambda x: x["error_percent"],
        reverse=True
    )[:5]

    return metrics
