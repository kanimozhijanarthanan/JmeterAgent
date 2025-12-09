import os
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableBranch, RunnableLambda, RunnablePassthrough

from agent.tools.file_utils import (
    get_today_jtl_path,
    get_today_summary_path,
    file_exists,
)
from agent.tools.jmeter_runner import run_jmeter_test
from agent.tools.jtl_to_summary import generate_summary_from_jtl
from agent.tools.jtl_analyzer import parse_summary_report

load_dotenv()


def get_llm():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY not set in .env")

    return ChatGroq(
        model_name="llama-3.1-8b-instant",
        api_key=api_key,
    )


def ensure_today_summary_exists() -> str:
    """
    Ensure today's summary CSV exists.

    Logic:
      - If today's summary exists: use it
      - Else:
          - If today's JTL exists: convert it
          - Else: run JMeter to create JTL, then convert
    """
    summary_path = get_today_summary_path()
    if file_exists(summary_path):
        return summary_path

    jtl_path = get_today_jtl_path()
    if not file_exists(jtl_path):
        # run JMeter to create today's JTL
        jtl_path = run_jmeter_test()

    # generate summary from JTL
    generate_summary_from_jtl(jtl_path, summary_path)
    return summary_path


def analyze_today_summary():
    summary_path = ensure_today_summary_exists()
    metrics = parse_summary_report(summary_path)
    return metrics


def build_agent():
    llm = get_llm()

    base_prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            "You are a senior performance test engineer. "
            "Given JMeter summary metrics, provide clear analysis and practical recommendations."
        ),
        ("human", "{input}")
    ])

    def run_analysis(_):
        metrics = analyze_today_summary()
        prompt = (
            "Analyse this JMeter Summary Report and give:\n"
            "- Overall performance summary\n"
            "- Key bottlenecks\n"
            "- High-risk transactions (by latency and error %)\n"
            "- Concrete tuning recommendations\n\n"
            f"Metrics JSON:\n{metrics}"
        )
        return llm.invoke(prompt)

    router = RunnableBranch(
        (
            lambda x: "analyse" in x["input"].lower()
            or "analyze" in x["input"].lower(),
            RunnableLambda(run_analysis),
        ),
        base_prompt | llm,
    )

    return RunnablePassthrough() | router
