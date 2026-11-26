# Nadim AI Telegram Bot (বাংলা Setup Guide)

## ফিচার
- Telegram Bot API webhook
- OpenAI Responses API দিয়ে AI chat
- বাংলা ও ইংরেজি উত্তর
- প্রতি chat-এর সাম্প্রতিক কথোপকথনের context
- `/start`, `/help`, `/reset`
- webhook secret token যাচাই
- SQLite conversation history
- Render deploy blueprint (`render.yaml`)

## ধাপ ১: BotFather থেকে Telegram Bot বানাও
1. Telegram-এ `@BotFather` খুলে `/start` পাঠাও।
2. `/newbot` পাঠাও।
3. Display name দাও, যেমন `Nadim AI Assistant`।
4. Unique username দাও, যা `bot` দিয়ে শেষ হবে।
5. BotFather-এর token গোপন রাখো। কাউকে পাঠাবে না।

## ধাপ ২: OpenAI API Key
1. https://platform.openai.com/api-keys খুলে API key তৈরি করো।
2. API billing/credits সেটআপ করো। ChatGPT subscription API usage-এর বিল নয়।
3. API key গোপন রাখো; GitHub-এ commit করবে না।

## ধাপ ৩: GitHub-এ আপলোড
1. GitHub-এ Private repository তৈরি করো।
2. ZIP extract করে ফাইলগুলো repository-তে upload করো।
3. `.env` বা API keys কখনো repository-তে দেবে না।

## ধাপ ৪: Render deploy
1. https://render.com/ এ লগইন করো।
2. New → Blueprint নির্বাচন করে GitHub repository connect করো।
3. Render `render.yaml` পড়ে Web Service ও persistent disk তৈরি করার প্রস্তাব দেবে।
4. Environment variables-এ তিনটি secret বসাও:
   - `TELEGRAM_BOT_TOKEN`: BotFather token
   - `OPENAI_API_KEY`: OpenAI API key
   - `TELEGRAM_WEBHOOK_SECRET`: নিজের তৈরি random secret (A-Z, a-z, 0-9, underscore, hyphen; 1-256 chars)
5. Blueprint deploy করো। Render service-এর URL হবে `https://...onrender.com`।

যদি Blueprint disk/plan সংক্রান্ত পরিবর্তন চায়, Render Dashboard-এ প্রদর্শিত বর্তমান plan ও disk availability অনুসারে নির্বাচন করো। Persistent disk paid হতে পারে। Free instance-এ নির্ভরযোগ্য 24/7 uptime নিশ্চিত নয়।

## ধাপ ৫: Telegram webhook যুক্ত করা
Render Dashboard → তোমার Web Service → Shell খুলে চালাও:
```bash
python set_webhook.py
```
এই script Render-এর `RENDER_EXTERNAL_URL` ব্যবহার করে Telegram webhook configure করবে। সফল হলে Telegram API `{"ok":true,...}` দেখাবে।

যদি Render Shell না থাকে, স্থানীয় Python-এ `set_webhook.py` চালাতে হলে `TELEGRAM_BOT_TOKEN`, `RENDER_EXTERNAL_URL` (Render service URL) এবং `TELEGRAM_WEBHOOK_SECRET` environment variable হিসেবে সেট করতে হবে।

## ধাপ ৬: পরীক্ষা
1. Telegram-এ নিজের bot username খুলে Start চাপো।
2. `তুমি কে?` লিখে পাঠাও।
3. `/help` এবং `/reset` পরীক্ষা করো।
4. Render Logs-এ error আছে কি না দেখো।
5. Service health পরীক্ষা: `https://YOUR-SERVICE.onrender.com/health`

## গুরুত্বপূর্ণ
- Public bot হওয়ায় যে কেউ ব্যবহার করতে পারবে। API usage-এর খরচ তোমার OpenAI account-এ হবে।
- এই starter-এ per-user rate limit, admin dashboard, group-chat support, image/voice handling, এবং abuse moderation নেই। Public launch-এর আগে rate limit ও usage budget যোগ করা ভালো।
- SQLite history persistent disk-এ রাখা হয়েছে। Render disk না থাকলে DB_PATH-কে writable persistent storage-এ পরিবর্তন করতে হবে।
- AI ভুল উত্তর দিতে পারে; গুরুত্বপূর্ণ তথ্য যাচাই করো।
- Telegram Bot API ও OpenAI API-এর বর্তমান নীতি, মূল্য ও সীমা প্রযোজ্য।
- Token বা API key কাউকে দেবে না।

## অফিসিয়াল লিংক
- BotFather: https://t.me/BotFather
- Telegram Bot API: https://core.telegram.org/bots/api
- OpenAI API keys: https://platform.openai.com/api-keys
- OpenAI API docs: https://developers.openai.com/api/docs/
- Render: https://render.com/docs
