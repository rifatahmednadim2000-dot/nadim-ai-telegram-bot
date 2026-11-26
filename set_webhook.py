import os
import requests

token = os.environ["TELEGRAM_BOT_TOKEN"]
render_url = os.environ["RENDER_EXTERNAL_URL"].rstrip("/")
secret = os.environ["TELEGRAM_WEBHOOK_SECRET"]

response = requests.post(
    f"https://api.telegram.org/bot{token}/setWebhook",
    json={
        "url": f"{render_url}/webhook",
        "secret_token": secret,
        "allowed_updates": ["message", "edited_message"],
        "drop_pending_updates": True
    },
    timeout=20
)
print(response.status_code)
print(response.text)
response.raise_for_status()
