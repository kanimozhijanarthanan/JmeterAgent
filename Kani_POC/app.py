import streamlit as st
import pandas as pd
import o
from agent.main_agent import build_agent
from agent.tools.jtl_analyzer import parse_jtl_or_csv
from agent.tools.jmeter_runner import run_jmeter_test
from agent.tools.file_utils import get_today_filename, file_exists

st.set_page_config(page_title="Performance Test AI Analyzer", layout="wide")

st.title("🚀 Performance Test AI Analyzer (Groq Powered)")
agent = build_agent()

# Sidebar
st.sidebar.header("Actions")

mode = st.sidebar.selectbox(
    "Choose an action",
    ["Analyze Today's Result", "Upload JTL/CSV", "Run JMeter Test", "About"]
)

# -------------------------------
# MODE 1: Analyze Today's Result
# -------------------------------
if mode == "Analyze Today's Result":
    st.subheader("📊 Today's Performance Report")

    today_file = get_today_filename()

    if not file_exists(today_file):
        st.warning("No JTL file found for today. Running JMeter test automatically...")
        today_file = run_jmeter_test()

    with st.spinner("Analyzing JTL..."):
        metrics = parse_jtl_or_csv(today_file)
        ai_result = agent.invoke({"input": "analyse today's result"})

    st.success("Analysis Complete!")

    st.write("### 📁 RAW METRICS")
    st.json(metrics)

    st.write("### 🤖 AI Insights (Groq)")
    st.write(ai_result)

# -------------------------------
# MODE 2: Upload File
# -------------------------------
elif mode == "Upload JTL/CSV":
    st.subheader("📤 Upload a JTL or CSV file for analysis")

    uploaded_file = st.file_uploader("Upload your JTL/CSV", type=["jtl", "csv"])

    if uploaded_file:
        df = pd.read_csv(uploaded_file)
        st.write("### 📄 Parsed File Preview")
        st.dataframe(df)

        metrics = {
            "total_samples": len(df),
            "avg_elapsed": float(df["elapsed"].mean()),
            "max_elapsed": float(df["elapsed"].max()),
            "min_elapsed": float(df["elapsed"].min()),
            "success_rate": float(df["success"].mean() * 100),
            "labels": df["label"].unique().tolist(),
        }

        st.write("### 📊 Metrics Extracted")
        st.json(metrics)

        # Ask AI to interpret
        prompt = f"Analyze these performance test metrics:\n{metrics}"
        ai_response = agent.invoke({"input": prompt})

        st.write("### 🤖 AI Insights")
        st.write(ai_response)

# -------------------------------
# MODE 3: Run JMeter Test
# -------------------------------
elif mode == "Run JMeter Test":
    st.subheader("🏃 Run JMeter Test")

    if st.button("Run JMeter Now"):
        with st.spinner("Running JMeter..."):
            output_path = run_jmeter_test()
        st.success(f"JMeter Test Completed! File saved: {output_path}")

# -------------------------------
# MODE 4: About
# -------------------------------
else:
    st.subheader("ℹ️ About This Tool")
    st.write("""
    This AI-powered performance testing tool:

    - Runs JMeter tests automatically  
    - Parses JTL/CSV output  
    - Generates insights using Groq LLM  
    - Helps identify bottlenecks  
    - Produces readable reports  

    Built with:
    - Python  
    - Streamlit  
    - Groq (Llama 3 models)  
    - LangChain LCEL  
    """)

