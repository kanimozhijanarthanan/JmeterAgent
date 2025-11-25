import os
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableBranch, RunnableLambda, RunnablePassthrough

from agent.tools.file_utils import file_exists, get_today_filename
from agent.tools.jmeter_runner import run_jmeter_test
from agent.tools.jtl_analyzer import parse_jtl_or_csv

load_dotenv()

def get_llm():
    return ChatGroq(
        model_name="llama-3.1-8b-instant",
        api_key=os.getenv("GROQ_API_KEY")
    )

# ----------- DIRECT PYTHON FUNCTION (NO TOOL) -----------
def analyze_today_jtl():
    """Runs JMeter if file missing, then parses today's JTL file."""
    print("Running analyze_today_jtl...")

    today_file = get_today_filename()

    if not file_exists(today_file):
        print("No file for today — running JMeter...")
        today_file = run_jmeter_test()

    return parse_jtl_or_csv(today_file)


def build_agent():
    llm = get_llm()

    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a performance test analysis expert."),
        ("human", "{input}")
    ])

    # Branch logic: detect commands
    branch = RunnableBranch(
        (
            lambda x: "analyse" in x["input"].lower(),
            RunnableLambda(lambda _: analyze_today_jtl())
            | RunnableLambda(lambda result: f"Analyse these metrics:\n{result}")
            | llm
        ),
        prompt | llm
    )

    return RunnablePassthrough() | branch
