"""Quick script to set up Telegram webhook."""
import requests
import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
WEBHOOK_URL = input("Enter your webhook URL (e.g., https://abc123.ngrok.io/webhook/telegram): ")

if not BOT_TOKEN:
    print("❌ TELEGRAM_BOT_TOKEN not found in .env file")
    exit(1)

print(f"\n🔗 Setting webhook to: {WEBHOOK_URL}")

response = requests.post(
    f"https://api.telegram.org/bot{BOT_TOKEN}/setWebhook",
    json={"url": WEBHOOK_URL}
)

result = response.json()
print(f"\n{'✅' if result.get('ok') else '❌'} Response:")
print(result)

# Get webhook info
print("\n📊 Webhook Info:")
info_response = requests.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getWebhookInfo")
print(info_response.json())
