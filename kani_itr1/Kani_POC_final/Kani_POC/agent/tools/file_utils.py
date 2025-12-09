import os
from datetime import date
from config import RESULTS_DIR

def today_str() -> str:
    """Return today's date as YYYY-MM-DD."""
    return date.today().isoformat()

def get_today_jtl_path() -> str:
    """JTL path for today's run."""
    os.makedirs(RESULTS_DIR, exist_ok=True)
    return os.path.join(RESULTS_DIR, f"{today_str()}.jtl")

def get_today_summary_path() -> str:
    """Summary CSV path for today's run."""
    os.makedirs(RESULTS_DIR, exist_ok=True)
    return os.path.join(RESULTS_DIR, f"{today_str()}_summary.csv")

def file_exists(path: str) -> bool:
    return os.path.exists(path)
