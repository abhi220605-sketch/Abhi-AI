# Telegram AI Chat Bot (free stack)

Gemini (free API) + python-telegram-bot + MongoDB Atlas + Render + UptimeRobot.

## Features
- Start par language: Hindi / Hinglish / English (/language se badlo)
- Kisi bhi sawal ka jawab, conversation memory (last 30 messages), regenerate button
- Personas: Assistant, Dost (human-like), Teacher, Coder, Creative, Professional, + /setpersona custom
- Photo samajhna, voice message samajhna (transcript ke saath), PDF / text / code file padhna
- Live web search (/search, /websearch) with sources
- /imagine (AI image), /speak (text to speech), /translate
- Tools: /summarize /explain /code /fix /rewrite /email /ideas /quiz /poem
- /export, /me, group support (@mention ya reply ya /ask)
- Admin: /stats /broadcast /ban /unban
- Daily limit + cooldown (free quota bachane ke liye)

## Deploy
1. @BotFather -> /newbot -> token.
2. https://aistudio.google.com/apikey se free Gemini key lo.
3. MongoDB Atlas M0 cluster, Network Access me `0.0.0.0/0`, connection string copy karo.
4. Repo GitHub par push karo.
5. Render -> New Web Service -> repo -> Free plan. Build: `pip install -r requirements.txt`, Start: `python main.py`.
6. Environment: BOT_TOKEN, GEMINI_API_KEYS, MONGO_URI, ADMIN_ID, PYTHON_VERSION=3.11.9.
7. UptimeRobot -> HTTP(s) monitor -> `https://<app>.onrender.com/health` -> 5 min.
8. Telegram par /start.

## Notes
- Model names badalte rehte hain. Agar "setting me dikkat" error aaye to AI Studio me available model dekho aur `GEMINI_MODELS` env me daalo.
- Free quota kam pade to 2-3 Google accounts ki keys `GEMINI_API_KEYS` me comma se daalo.
- /imagine free Pollinations service use karta hai, kabhi slow ya down ho sakti hai.
- Bot group me privacy mode ON ho tab bhi mention/reply/commands par kaam karta hai.
