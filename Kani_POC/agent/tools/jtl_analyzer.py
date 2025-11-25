import pandas as pd

def parse_jtl_or_csv(path):
    """Parses a JTL/CSV file and extracts important test metrics."""
    df = pd.read_csv(path)

    metrics = {
        "total_samples": len(df),
        "avg_elapsed": float(df["elapsed"].mean()),
        "max_elapsed": float(df["elapsed"].max()),
        "min_elapsed": float(df["elapsed"].min()),
        "success_rate": float(df["success"].mean() * 100),
        "unique_labels": df["label"].unique().tolist(),
    }

    return metrics
