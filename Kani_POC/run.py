from agent.main_agent import build_agent

agent = build_agent()

response = agent.invoke({"input": "analyse today's result"})
print("\n=== RESPONSE ===\n")
print(response)
