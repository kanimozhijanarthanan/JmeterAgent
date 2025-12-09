import re
from datetime import date, datetime, timedelta
import os
from typing import Tuple, Optional
import pandas as pd

from config import RESULTS_DIR
from agent.tools.jtl_to_summary import generate_summary_from_jtl
from agent.tools.jtl_analyzer import parse_summary_report

MONTHS = {
    m.lower(): i
    for i, m in enumerate(
        [
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ],
        start=1,
    )
}


def _parse_simple_date_token(token: str, ref: date) -> Optional[date]:
    t = token.strip().lower()
    if t in ("today", "todays", "today's"):
        return ref
    if t in ("yesterday",):
        return ref - timedelta(days=1)

    # ISO date
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", token)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))

    # Patterns like '17 november' or '17th november'
    m = re.match(r"(\d{1,2})(?:st|nd|rd|th)?\s+([a-zA-Z]+)(?:\s+(\d{4}))?", token)
    if m:
        day = int(m.group(1))
        mon = m.group(2).lower()
        yr = int(m.group(3)) if m.group(3) else ref.year
        mon_num = MONTHS.get(mon)
        if mon_num:
            try:
                return date(yr, mon_num, day)
            except ValueError:
                return None
    return None


def extract_two_dates(text: str, ref: Optional[date] = None) -> Tuple[Optional[date], Optional[date]]:
    """Try to extract two date objects from free text.

    Handles:
      - 'today' / 'yesterday'
      - '17th november' / '17 november'
      - 'YYYY-MM-DD'
      - phrases like 'compare X and Y'
    """
    if ref is None:
        ref = date.today()
    txt = text.lower()

    # look for 'today' and 'yesterday' explicitly
    if "today" in txt and "yesterday" in txt:
        return ref, ref - timedelta(days=1)

    # find all ISO dates
    iso = re.findall(r"\d{4}-\d{2}-\d{2}", text)
    if len(iso) >= 2:
        d1 = _parse_simple_date_token(iso[0], ref)
        d2 = _parse_simple_date_token(iso[1], ref)
        return d1, d2

    # find ISO-like filenames such as '2025-11-16.jtl' or full paths containing dates
    iso_files = re.findall(r"(\d{4}-\d{2}-\d{2})(?:\.jtl|_summary\.csv|\.csv)?", text)
    if len(iso_files) >= 2:
        d1 = _parse_simple_date_token(iso_files[0], ref)
        d2 = _parse_simple_date_token(iso_files[1], ref)
        return d1, d2

    # find tokens like '17th november' or '17 november'
    date_tokens = re.findall(r"\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]+(?:\s+\d{4})?", text)
    if len(date_tokens) >= 2:
        d1 = _parse_simple_date_token(date_tokens[0], ref)
        d2 = _parse_simple_date_token(date_tokens[1], ref)
        return d1, d2

    # handle cases like '16 and 17 november' where month appears once
    m_single_month = re.search(r"(\d{1,2}(?:st|nd|rd|th)?)\s+(?:and|,)\s+(\d{1,2}(?:st|nd|rd|th)?)\s+([A-Za-z]+)(?:\s+(\d{4}))?", text)
    if m_single_month:
        t1 = f"{m_single_month.group(1)} {m_single_month.group(3)} {m_single_month.group(4) or ref.year}"
        t2 = f"{m_single_month.group(2)} {m_single_month.group(3)} {m_single_month.group(4) or ref.year}"
        d1 = _parse_simple_date_token(t1, ref)
        d2 = _parse_simple_date_token(t2, ref)
        return d1, d2

    # try pattern 'compare X and Y' where X and Y are small tokens
    m = re.search(r"compare\s+([a-z0-9\-\s]+?)\s+(?:and|vs|vs\.|vs)\s+([a-z0-9\-\s]+)", text, flags=re.I)
    if m:
        t1 = m.group(1).strip()
        t2 = m.group(2).strip()
        d1 = _parse_simple_date_token(t1, ref)
        d2 = _parse_simple_date_token(t2, ref)
        return d1, d2

    # fallback: look for single 'today' or 'yesterday' comparisons like 'compare today and yesterday'
    if "compare" in txt and "today" in txt and "yesterday" in txt:
        return ref, ref - timedelta(days=1)

    return None, None


def _summary_path_for_date(d: date) -> Tuple[str, str]:
    """Return (jtl_path, summary_path) for given date object."""
    iso = d.isoformat()
    jtl_path = os.path.join(RESULTS_DIR, f"{iso}.jtl")
    summary_path = os.path.join(RESULTS_DIR, f"{iso}_summary.csv")
    return jtl_path, summary_path


def ensure_summary_for_date(d: date) -> str:
    """Ensure a summary CSV exists for date d; generate from JTL if needed. Returns summary path."""
    jtl_path, summary_path = _summary_path_for_date(d)
    if os.path.exists(summary_path):
        return summary_path
    if os.path.exists(jtl_path):
        # generate
        generate_summary_from_jtl(jtl_path, summary_path)
        return summary_path
    raise FileNotFoundError(f"Neither summary nor JTL found for {d.isoformat()} at {jtl_path} / {summary_path}")


def compare_dates(d1: date, d2: date) -> dict:
    """Compare two dates' summaries and return a dict with metrics, comparison table (pandas DataFrame), and insights."""
    s1 = ensure_summary_for_date(d1)
    s2 = ensure_summary_for_date(d2)

    m1 = parse_summary_report(s1)
    m2 = parse_summary_report(s2)

    labels1 = {l['label']: l for l in m1.get('labels', [])}
    labels2 = {l['label']: l for l in m2.get('labels', [])}
    all_labels = sorted(set(labels1.keys()) | set(labels2.keys()))

    rows = []
    for lbl in all_labels:
        a = labels1.get(lbl, {})
        b = labels2.get(lbl, {})
        row = {
            'label': lbl,
            'samples_a': a.get('samples', 0),
            'samples_b': b.get('samples', 0),
            'avg_a': a.get('average', 0.0),
            'avg_b': b.get('average', 0.0),
            'p95_a': a.get('p95', 0.0),
            'p95_b': b.get('p95', 0.0),
            'error_a': a.get('error_percent', 0.0),
            'error_b': b.get('error_percent', 0.0),
            'throughput_a': a.get('throughput', 0.0),
            'throughput_b': b.get('throughput', 0.0),
        }
        # deltas
        def pct_change(old, new):
            try:
                if old == 0:
                    return None
                return (new - old) / old * 100.0
            except Exception:
                return None

        row['avg_delta_pct'] = pct_change(row['avg_a'], row['avg_b'])
        row['error_delta_pct'] = pct_change(row['error_a'], row['error_b'])
        row['throughput_delta_pct'] = pct_change(row['throughput_a'], row['throughput_b'])
        rows.append(row)

    comp_df = pd.DataFrame(rows)

    # Insights
    insights = []
    overall_a = m1.get('overall', {})
    overall_b = m2.get('overall', {})
    # compare error
    err_a = overall_a.get('error_percent', 0)
    err_b = overall_b.get('error_percent', 0)
    if err_b > err_a:
        insights.append(f"Overall error increased from {err_a:.2f}% to {err_b:.2f}%.")
    elif err_b < err_a:
        insights.append(f"Overall error decreased from {err_a:.2f}% to {err_b:.2f}%.")
    else:
        insights.append(f"Overall error unchanged at {err_a:.2f}%.")

    # latency
    p95_a = overall_a.get('p95', 0)
    p95_b = overall_b.get('p95', 0)
    if p95_b > p95_a:
        insights.append(f"p95 latency increased from {p95_a:.0f} ms to {p95_b:.0f} ms.")
    elif p95_b < p95_a:
        insights.append(f"p95 latency decreased from {p95_a:.0f} ms to {p95_b:.0f} ms.")
    else:
        insights.append(f"p95 latency unchanged at {p95_a:.0f} ms.")

    # top offenders change
    top_latency_a = max(m1.get('labels', []), key=lambda x: x.get('p95', 0), default=None)
    top_latency_b = max(m2.get('labels', []), key=lambda x: x.get('p95', 0), default=None)
    if top_latency_a and top_latency_b and top_latency_a.get('label') != top_latency_b.get('label'):
        insights.append(f"Top p95 moved from '{top_latency_a.get('label')}' to '{top_latency_b.get('label')}'.")

    result = {
        'date_a': d1.isoformat(),
        'date_b': d2.isoformat(),
        'metrics_a': m1,
        'metrics_b': m2,
        'comparison_df': comp_df,
        'insights': insights,
        'summary_path_a': s1,
        'summary_path_b': s2,
    }

    return result
