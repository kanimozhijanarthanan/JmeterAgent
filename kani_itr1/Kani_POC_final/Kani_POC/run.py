from agent.main_agent import build_agent

if __name__ == "__main__":
    agent = build_agent()
    response = agent.invoke({"input": "analyse today's result"})
    content = getattr(response, "content", str(response))

    print("\n===== AI PERFORMANCE ANALYSIS =====\n")
    print(content)
