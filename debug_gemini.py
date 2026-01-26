from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
import os
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")
print(f"API Key present: {bool(api_key)}")

model = ChatGoogleGenerativeAI(model="gemini-2.0-flash", google_api_key=api_key)

msgs = [
    SystemMessage(content="You are a Technical Lead.\n1. Analyze request.\n"),
    HumanMessage(content="approve")
]

try:
    print("Invoking model...")
    res = model.invoke(msgs)
    print("Success:", res.content)
except Exception as e:
    print("Error:", e)
