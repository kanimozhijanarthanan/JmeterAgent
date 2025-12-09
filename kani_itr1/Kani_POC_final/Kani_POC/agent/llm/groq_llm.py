from langchain_groq import ChatGroq
from config import GROQ_API_KEY

def get_groq_llm():
    return ChatGroq(
        api_key=GROQ_API_KEY,
        model="llama-3.1-8b-instant",   # FAST + FREE
        temperature=0.2
    )
