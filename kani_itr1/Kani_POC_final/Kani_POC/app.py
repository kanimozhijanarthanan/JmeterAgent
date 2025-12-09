import streamlit as st
import pandas as pd
import os
from datetime import date

try:
    import altair as alt
except Exception:
    alt = None

from agent.main_agent import build_agent
from agent.tools.file_utils import get_today_summary_path, file_exists
from agent.tools.jtl_analyzer import parse_summary_report
from agent.tools.jtl_comparator import extract_two_dates, compare_dates


st.set_page_config(page_title="JMeter Summary AI Analyzer", layout="wide")
st.title("🚀 JMeter Summary Report – AI Analyzer")


# ---------------- Helpers (defined first) ----------------


def load_summary_df(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip() for c in df.columns]
    # Normalize Error % to numeric without percent sign
    if "Error %" in df.columns:
        df["Error %"] = df["Error %"].astype(str).str.replace("%", "", regex=False)
        df["Error %"] = pd.to_numeric(df["Error %"], errors="coerce").fillna(0)
    return df


def generate_recommendations(metrics: dict) -> list:
    recs = []
    overall = metrics.get("overall", {})
    labels = metrics.get("labels", [])

    err = overall.get("error_percent", 0) or 0
    p95 = overall.get("p95", 0) or 0
    throughput = overall.get("throughput", 0) or 0

    if err > 1:
        recs.append(f"Investigate high overall errors ({err:.2f}%). Prioritise failing transactions.")
    else:
        recs.append("Errors are low overall; prioritise latency and capacity tests.")

    if p95 > 2000:
        recs.append(f"High p95 latency ({p95:.0f} ms) — profile slow endpoints and optimize DB/calls.")
    elif p95 > 500:
        recs.append(f"Moderate p95 latency ({p95:.0f} ms) — review heavy endpoints and caching.")
    else:
        recs.append(f"p95 latency acceptable ({p95:.0f} ms). Focus on throughput scaling tests.")

    if throughput < 1:
        recs.append("Low throughput — ensure test concurrency and think-time reflect real load.")
    else:
        recs.append(f"Throughput {throughput:.3f} req/sec — run ramp-up tests to find saturation point.")

    if labels:
        try:
            top_latency = max(labels, key=lambda x: x.get("average", 0))
            if top_latency.get("average", 0) > 0:
                recs.append(
                    f"Tune '{top_latency.get('label')}' (avg {top_latency.get('average'):.0f} ms): cache, reduce payload, or parallelize.")
        except Exception:
            pass
        try:
            err_labels = sorted(labels, key=lambda x: x.get("error_percent", 0), reverse=True)
            if err_labels and err_labels[0].get("error_percent", 0) > 0:
                recs.append(
                    f"Fix '{err_labels[0].get('label')}' errors ({err_labels[0].get('error_percent'):.2f}%) — add retries/logging and examine server logs."
                )
        except Exception:
            pass

    return recs[:6]


def render_summary(df: pd.DataFrame) -> None:
    st.subheader("📄 Raw Summary Report")
    st.dataframe(df, use_container_width=True)

    # Separate TOTAL row if present
    total_row = None
    if "Label" in df.columns:
        total_mask = df["Label"].astype(str).str.upper() == "TOTAL"
        if total_mask.any():
            total_row = df[total_mask].iloc[0]
            df_labels = df[~total_mask].copy()
        else:
            df_labels = df.copy()
    else:
        df_labels = df.copy()

    # KPIs
    st.subheader("📌 Key Metrics")
    col1, col2, col3, col4 = st.columns(4)

    try:
        if total_row is not None:
            total_samples = int(total_row.get("# Samples", df_labels["# Samples"].sum()))
            avg_resp = float(total_row.get("Average", df_labels["Average"].mean()))
            err_pct = float(total_row.get("Error %", df_labels["Error %"].mean()))
            total_throughput = float(total_row.get("Throughput", df_labels["Throughput"].sum()))
        else:
            total_samples = int(df_labels["# Samples"].sum())
            avg_resp = float(df_labels["Average"].mean())
            err_pct = float(df_labels["Error %"].mean())
            total_throughput = float(df_labels["Throughput"].sum())

        col1.metric("Total Samples", f"{total_samples}")
        col2.metric("Avg Response Time (ms)", f"{avg_resp:.2f}")
        col3.metric("Error %", f"{err_pct:.2f}%")
        col4.metric("Total Throughput (req/sec)", f"{total_throughput:.3f}")
    except Exception:
        col1.metric("Total Samples", "-")
        col2.metric("Avg Response Time (ms)", "-")
        col3.metric("Error %", "-")
        col4.metric("Total Throughput (req/sec)", "-")

    # Composite visual
    st.subheader("📈 Intelligent Summary Visual")
    chart_df = df_labels.copy()
    for c in ["Average", "Throughput", "Error %", "# Samples"]:
        if c not in chart_df.columns:
            chart_df[c] = 0
    # map p95 from common CSV column name if present
    if "95% Line" in chart_df.columns:
        chart_df["p95"] = pd.to_numeric(chart_df["95% Line"], errors="coerce").fillna(0)
    elif "p95" in chart_df.columns:
        chart_df["p95"] = pd.to_numeric(chart_df["p95"], errors="coerce").fillna(0)
    else:
        chart_df["p95"] = 0
    chart_df["Average"] = pd.to_numeric(chart_df["Average"], errors="coerce").fillna(0)
    chart_df["Throughput"] = pd.to_numeric(chart_df["Throughput"], errors="coerce").fillna(0)
    chart_df["Error %"] = pd.to_numeric(chart_df["Error %"], errors="coerce").fillna(0)
    chart_df["# Samples"] = pd.to_numeric(chart_df["# Samples"], errors="coerce").fillna(0)

    chart_df = chart_df.sort_values(by="Average", ascending=False)

    if not chart_df.empty and "Label" in chart_df.columns:
        display_df = chart_df[["Label", "Average", "Throughput", "Error %", "# Samples", "p95"]].copy()
        # improve types
        for c in ["Average", "Throughput", "Error %", "# Samples", "p95"]:
            display_df[c] = pd.to_numeric(display_df[c], errors="coerce").fillna(0)

        if alt is not None:
            # Prepare data with better label formatting
            display_df["_order"] = display_df["Average"].rank(method="first", ascending=False)
            chart_source = display_df.sort_values("_order").reset_index(drop=True)
            label_order = chart_source["Label"].tolist()

            # Normalize metrics to comparable scale for visualization
            chart_source_normalized = chart_source.copy()
            chart_source_normalized["Avg Response Time (ms)"] = chart_source["Average"]
            chart_source_normalized["Throughput (req/sec)"] = chart_source["Throughput"] * 100  # Scale up for visibility
            chart_source_normalized["Error Rate (%)"] = chart_source["Error %"]

            # Create a melted dataframe for multi-line chart
            melted_data = pd.melt(
                chart_source_normalized,
                id_vars=["Label"],
                value_vars=["Avg Response Time (ms)", "Throughput (req/sec)", "Error Rate (%)"],
                var_name="Metric",
                value_name="Value"
            )

            # Create multi-line chart with bright colors
            line_chart = alt.Chart(melted_data).mark_line(point=True, size=3).encode(
                x=alt.X("Label:N", 
                        axis=alt.Axis(labelAngle=-45, labelFontSize=13, labelPadding=8, title=None)),
                y=alt.Y("Value:Q", 
                        axis=alt.Axis(title="Metric Values", titleFontSize=14, labelFontSize=12)),
                color=alt.Color("Metric:N", 
                               scale=alt.Scale(domain=["Avg Response Time (ms)", "Throughput (req/sec)", "Error Rate (%)"],
                                            range=["#FF1744", "#00E676", "#2979F3"]),
                               legend=alt.Legend(title="Metrics", titleFontSize=13, labelFontSize=12)),
                strokeDash=alt.StrokeDash("Metric:N", 
                                         scale=alt.Scale(domain=["Avg Response Time (ms)", "Throughput (req/sec)", "Error Rate (%)"],
                                                        range=[[1,0], [1,0], [1,0]]),
                                         legend=None),
                tooltip=["Label:N", "Metric:N", alt.Tooltip("Value:Q", format=".2f")]
            ).properties(
                title=alt.TitleParams(
                    text="📈 Performance Metrics - Combined View",
                    fontSize=18,
                    font="Arial",
                    anchor="start",
                    color="#1a1a1a"
                ),
                height=400,
                width=1000
            )

            # Add larger circle markers
            circle_chart = alt.Chart(melted_data).mark_circle(size=120, opacity=0.8).encode(
                x=alt.X("Label:N"),
                y=alt.Y("Value:Q"),
                color=alt.Color("Metric:N", 
                               scale=alt.Scale(domain=["Avg Response Time (ms)", "Throughput (req/sec)", "Error Rate (%)"],
                                            range=["#FF1744", "#00E676", "#2979F3"]),
                               legend=None),
                tooltip=["Label:N", "Metric:N", alt.Tooltip("Value:Q", format=".2f")]
            )

            # Combine lines and circles
            chart = alt.layer(line_chart, circle_chart).configure_axis(
                labelFontSize=12,
                titleFontSize=14,
                grid=True,
                gridOpacity=0.15,
                gridColor="#ddd"
            ).configure_view(
                stroke=None,
                continuousWidth=1000,
                continuousHeight=400
            ).configure_title(
                fontSize=18,
                font="Arial",
                anchor="start",
                color="#1a1a1a"
            ).configure_legend(
                titleFontSize=13,
                labelFontSize=12,
                strokeColor="gray",
                fillColor="#f0f0f0",
                padding=10
            )
            
            st.altair_chart(chart, use_container_width=True)
        else:
            st.markdown("**Install Altair for a richer chart (pip install altair).**")
            try:
                st.bar_chart(display_df.set_index("Label")["Average"]) 
            except Exception:
                pass

    # Short insights
    try:
        total_samples_all = int(chart_df["# Samples"].sum())
        overall_avg = float(chart_df["Average"].mean())
        overall_err = float(chart_df["Error %"].mean())
        top_latency_label = chart_df.loc[chart_df["Average"].idxmax()]["Label"]
        top_error_label = chart_df.loc[chart_df["Error %"].idxmax()]["Label"]
        top_throughput_label = chart_df.loc[chart_df["Throughput"].idxmax()]["Label"]

        st.subheader("🔍 Key Insights (short)")
        st.markdown(
            f"- **Total samples:** {total_samples_all} — **Avg latency:** {overall_avg:.0f} ms.\n"
            f"- **Worst latency:** {top_latency_label} ({chart_df['Average'].max():.0f} ms).\n"
            f"- **Highest error %:** {top_error_label} ({chart_df['Error %'].max():.2f}%).\n"
            f"- **Top throughput:** {top_throughput_label} ({chart_df['Throughput'].max():.3f} req/sec).\n"
            f"- **Overall error %:** {overall_err:.2f}% — focus on high-error labels first."
        )
    except Exception:
        pass


# ---------------- Main UI ----------------


agent = build_agent()

prompt = st.text_area("Enter prompt for the agent", value="Analyse today's result", height=120)
run_pressed = st.button("Run Prompt")

summary_path = get_today_summary_path()
if file_exists(summary_path):
    st.success(f"Today's summary found: {summary_path}")
    try:
        df = load_summary_df(summary_path)
        render_summary(df)
        metrics = parse_summary_report(summary_path)
        recs = generate_recommendations(metrics)
        if recs:
            st.subheader("✅ Concise Recommendations")
            for r in recs:
                st.markdown(f"- {r}")
        overall = metrics.get('overall', {})
        st.subheader("🔎 Overall Summary")
        st.markdown(
            f"- **Total samples:** {overall.get('total_samples', '-') }  \n"
            f"- **Average:** {overall.get('average', 0):.2f} ms  \n"
            f"- **p95:** {overall.get('p95', 0):.0f} ms  \n"
            f"- **Error %:** {overall.get('error_percent', 0):.2f}%  \n"
            f"- **Throughput:** {overall.get('throughput', 0):.3f} req/sec"
        )
    except Exception as e:
        st.error(f"Failed to load existing summary: {e}")
else:
    st.info("Today's summary not found in `results/`. The agent will run JMeter when you click Run.")


if run_pressed:
    if "compare" in (prompt or "").lower():
        d1, d2 = extract_two_dates(prompt)
        if not d1 or not d2:
            st.error("Could not parse two dates from prompt. Try 'compare 17th and 16th November' or 'compare today and yesterday'.")
        else:
            try:
                result = compare_dates(d1, d2)
                st.subheader(f"Comparison: {result['date_a']} vs {result['date_b']}")
                st.markdown(f"**Summary A:** `{result['summary_path_a']}`  ")
                st.markdown(f"**Summary B:** `{result['summary_path_b']}`  ")

                comp_df = result['comparison_df'].copy()
                st.subheader("Comparison Table")

                # Build a transposed table: index=(Label, Metric), columns = [date_a, date_b]
                date_a = result.get('date_a')
                date_b = result.get('date_b')
                cols = [date_a, date_b]

                metrics = [
                    ("# Samples", "samples_a", "samples_b"),
                    ("Average (ms)", "avg_a", "avg_b"),
                    ("p95 (ms)", "p95_a", "p95_b"),
                    ("Error %", "error_a", "error_b"),
                    ("Throughput (req/sec)", "throughput_a", "throughput_b"),
                ]

                rows = []
                index = []
                for _, r in comp_df.iterrows():
                    lbl = r['label']
                    for mlabel, acol, bcol in metrics:
                        index.append((lbl, mlabel))
                        rows.append({date_a: r.get(acol), date_b: r.get(bcol)})

                idx = pd.MultiIndex.from_tuples(index, names=["Label", "Metric"])
                transposed = pd.DataFrame(rows, index=idx)
                # nicely format numeric columns
                for c in transposed.columns:
                    transposed[c] = pd.to_numeric(transposed[c], errors='coerce')

                st.dataframe(transposed.fillna("-"), use_container_width=True)

                # Comparison chart: grouped bars (avg) per label with p95 ticks
                if alt is not None and not comp_df.empty:
                    melt = comp_df.melt(id_vars=['label'], value_vars=['avg_a','avg_b','p95_a','p95_b','error_a','error_b','throughput_a','throughput_b'])
                    # We'll pivot a small frame for plotting
                    plot_rows = []
                    for _, r in comp_df.iterrows():
                        plot_rows.append({
                            'label': r['label'], 'date': date_a, 'avg': r.get('avg_a'), 'p95': r.get('p95_a'), 'error': r.get('error_a'), 'throughput': r.get('throughput_a')
                        })
                        plot_rows.append({
                            'label': r['label'], 'date': date_b, 'avg': r.get('avg_b'), 'p95': r.get('p95_b'), 'error': r.get('error_b'), 'throughput': r.get('throughput_b')
                        })
                    plot_df = pd.DataFrame(plot_rows)
                    # clean types
                    for c in ['avg','p95','error','throughput']:
                        plot_df[c] = pd.to_numeric(plot_df[c], errors='coerce').fillna(0)

                    # Limit labels shown if too many: keep top N by avg difference
                    max_bars = 25
                    if len(plot_df['label'].unique()) > max_bars:
                        # pick top labels by max(avg)
                        top_labels = plot_df.groupby('label')['avg'].max().nlargest(max_bars).index.tolist()
                        plot_df = plot_df[plot_df['label'].isin(top_labels)]

                    # Grouped bars with xOffset for side-by-side comparison
                    bars = alt.Chart(plot_df).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
                        x=alt.X('label:N', sort=None, axis=alt.Axis(labelAngle=-45, labelFontSize=11)),
                        y=alt.Y('avg:Q', title='Average (ms)'),
                        color=alt.Color('date:N', title='Date', scale=alt.Scale(scheme='tableau10')),
                        tooltip=[alt.Tooltip('label:N'), alt.Tooltip('date:N'), alt.Tooltip('avg:Q', format='.1f'), alt.Tooltip('p95:Q', format='.1f'), alt.Tooltip('error:Q', format='.2f'), alt.Tooltip('throughput:Q', format='.3f')],
                        xOffset=alt.XOffset('date:N')
                    ).properties(height=420)

                    # p95 tick overlay
                    ticks = alt.Chart(plot_df).mark_tick(color='black', thickness=1).encode(
                        x=alt.X('label:N', sort=None),
                        y=alt.Y('p95:Q'),
                        tooltip=[alt.Tooltip('p95:Q', format='.1f'), alt.Tooltip('date:N')],
                        xOffset=alt.XOffset('date:N')
                    )

                    chart = alt.layer(bars, ticks).properties(width='container')
                    st.altair_chart(chart, use_container_width=True)
                else:
                    st.info('Install Altair for a richer comparison chart (pip install altair).')

                st.subheader('🔎 Comparison Insights')
                for ins in result.get('insights', []):
                    st.markdown(f"- {ins}")

                try:
                    top_worsened = comp_df.loc[comp_df['avg_delta_pct'].dropna().abs().sort_values(ascending=False).index][:3]
                    if not top_worsened.empty:
                        st.subheader('Recommendations (comparison)')
                        for _, r in top_worsened.iterrows():
                            lbl = r['label']
                            pct = r['avg_delta_pct']
                            if pd.isna(pct):
                                continue
                            if pct > 0:
                                st.markdown(f"- `{lbl}` latency increased by {pct:.1f}% — profile and optimise critical calls.")
                            else:
                                st.markdown(f"- `{lbl}` latency decreased by {abs(pct):.1f}% — check what changed positively.")
                except Exception:
                    pass

            except Exception as e:
                st.error(f"Comparison failed: {e}")
    else:
        with st.spinner("Running agent..."):
            resp = agent.invoke({"input": prompt})

        content = getattr(resp, "content", str(resp))
        st.write(content)

        if file_exists(summary_path):
            try:
                df = load_summary_df(summary_path)
                st.success("Loaded today's summary from results/")
                render_summary(df)
                try:
                    metrics = parse_summary_report(summary_path)
                    recs = generate_recommendations(metrics)
                    if recs:
                        st.subheader("✅ Concise Recommendations")
                        for r in recs:
                            st.markdown(f"- {r}")
                except Exception as e:
                    st.error(f"Failed to generate recommendations: {e}")

            except Exception as e:
                st.error(f"Failed to load generated summary: {e}")
        else:
            st.info("Summary not available in `results/` after agent run.")


st.caption("Place your daily summary as `results/YYYY-MM-DD_summary.csv` in the `results/` folder. The agent can generate today's summary if missing.")
