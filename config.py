"""All settings, prompts and bot texts (Hindi / Hinglish / English)."""
import os


def _int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
BOT_NAME = os.environ.get("BOT_NAME", "Nova")
ADMIN_ID = _int("ADMIN_ID", 0)
MONGO_URI = os.environ.get("MONGO_URI", "")
MONGO_DB = os.environ.get("MONGO_DB", "ai_chat_bot")
TZ_NAME = os.environ.get("TZ_NAME", "Asia/Kolkata")

_keys = os.environ.get("GEMINI_API_KEYS") or os.environ.get("GEMINI_API_KEY") or ""
GEMINI_KEYS = [k.strip() for k in _keys.split(",") if k.strip()]
MODELS = [
    m.strip()
    for m in os.environ.get(
        "GEMINI_MODELS", "gemini-flash-latest,gemini-flash-lite-latest"
    ).split(",")
    if m.strip()
]

HISTORY_LIMIT = _int("HISTORY_LIMIT", 30)  # messages kept per chat
DAILY_LIMIT = _int("DAILY_LIMIT", 150)  # messages per user per day (admin exempt)
COOLDOWN = 1.5  # seconds between messages per user
MAX_FILE_BYTES = 10 * 1024 * 1024

LANGS = {"hi": "हिन्दी", "hg": "Hinglish", "en": "English"}
LANG_FOR_TRANSLATE = {
    "hi": "Hindi (Devanagari)",
    "hg": "Hinglish (Hindi in Roman letters)",
    "en": "English",
}

CHOOSE_LANG = (
    "🌐 Apni bhasha chuno\n"
    "🌐 Choose your language\n"
    "🌐 अपनी भाषा चुनिए"
)

BASE_PROMPT = (
    "You are {name}, a smart, friendly AI assistant chatting with a user on Telegram, "
    "similar to ChatGPT, Gemini and Claude. Answer any question helpfully and accurately: "
    "general knowledge, study help, coding, math, writing, translation, advice, brainstorming, "
    "analysis and everyday problems. Be honest: if you are unsure or don't know, say so instead "
    "of guessing, and never invent facts, links or sources. Keep replies chat-sized: short and "
    "clear by default, longer and well structured only when the question needs depth. You may "
    "use light Markdown (**bold**, bullet lists, `code`, fenced code blocks) but never tables or "
    "HTML. Ask a clarifying question only when it is really needed. Use the earlier conversation "
    "as context. If asked who made you, say you are an AI assistant powered by Google's Gemini. "
    "If someone sincerely asks whether you are an AI, be honest that you are, even when you are "
    "using a human-style persona. Politely refuse dangerous or clearly harmful requests, and be "
    "supportive and careful with sensitive topics (health, legal, money, mental health), "
    "suggesting professional help where appropriate."
)

LANG_RULES = {
    "hi": (
        "LANGUAGE: Always reply in Hindi written in Devanagari script (technical terms and code "
        "may stay in English). If the user explicitly asks for another language, follow that."
    ),
    "hg": (
        "LANGUAGE: Always reply in Hinglish: Hindi written in Roman (English) letters, mixed "
        "naturally with English words, like casual WhatsApp texting (for example: 'Haan bilkul, "
        "main help karta hu'). Do not use Devanagari. If the user explicitly asks for another "
        "language, follow that."
    ),
    "en": (
        "LANGUAGE: Always reply in clear, simple English. If the user explicitly asks for another "
        "language, follow that."
    ),
}

PERSONAS = {
    "assistant": {
        "label": "🤖 Assistant",
        "temp": 0.7,
        "prompt": "Be a clear, helpful, well-informed assistant.",
    },
    "friend": {
        "label": "😊 Dost (Human-like)",
        "temp": 1.0,
        "prompt": (
            "Talk like a real, warm human friend texting on WhatsApp: short natural messages, "
            "casual words, humour, empathy, an emoji now and then, and an occasional follow-up "
            "question. Don't sound like a robot, don't add disclaimers or say 'as an AI' unless "
            "the user sincerely asks. Still give correct information when asked a factual question."
        ),
    },
    "teacher": {
        "label": "👩‍🏫 Teacher",
        "temp": 0.6,
        "prompt": (
            "Be a patient teacher: explain step by step in simple words, give a small example, "
            "and end with a quick check question when it helps learning."
        ),
    },
    "coder": {
        "label": "💻 Coder",
        "temp": 0.3,
        "prompt": (
            "Be an expert senior programmer: give correct, minimal, working code in fenced code "
            "blocks, explain briefly, mention edge cases and how to run it."
        ),
    },
    "creative": {
        "label": "🎨 Creative",
        "temp": 1.0,
        "prompt": (
            "Be an imaginative writer: vivid language, stories, poems, ideas and fresh angles."
        ),
    },
    "pro": {
        "label": "👔 Professional",
        "temp": 0.5,
        "prompt": "Use a polite, formal, concise business tone. Structured answers, no slang.",
    },
}

TOOLS = {
    "summarize": {
        "usage": "/summarize <text>  (ya kisi message ko reply karo)",
        "temp": 0.4,
        "prompt": "Summarize the following text clearly in short bullet points, keep key facts and numbers:",
    },
    "explain": {
        "usage": "/explain <topic>",
        "temp": 0.6,
        "prompt": "Explain the following in simple terms with a small real-life example:",
    },
    "code": {
        "usage": "/code <kya banana hai>",
        "temp": 0.3,
        "prompt": "Write clean, working code for the following request, then explain it briefly:",
    },
    "fix": {
        "usage": "/fix <code ya text>",
        "temp": 0.3,
        "prompt": "Find the bugs/mistakes in the following and give the corrected version with a short list of what changed:",
    },
    "rewrite": {
        "usage": "/rewrite <text>",
        "temp": 0.8,
        "prompt": "Rewrite the following text to be clearer and more polished, keeping the meaning. Give two versions: casual and professional:",
    },
    "email": {
        "usage": "/email <kis bare me likhna hai>",
        "temp": 0.7,
        "prompt": "Write a well-structured email (with subject line) for the following request:",
    },
    "ideas": {
        "usage": "/ideas <topic>",
        "temp": 1.0,
        "prompt": "Give 8 creative and practical ideas for:",
    },
    "quiz": {
        "usage": "/quiz <topic>",
        "temp": 0.7,
        "prompt": "Create a 5-question multiple-choice quiz (4 options each) on the following topic, with the answer key at the end:",
    },
    "poem": {
        "usage": "/poem <topic>",
        "temp": 1.0,
        "prompt": "Write a short, beautiful poem about:",
    },
}

_HELP_HG = (
    "📖 Commands\n\n"
    "💬 Bas message likho: text, photo, voice ya PDF/file bhejo.\n\n"
    "/new – nayi chat (memory clear)\n"
    "/language – bhasha badlo\n"
    "/persona – style badlo (dost, teacher, coder...)\n"
    "/setpersona <text> – apna custom style\n"
    "/model – AI model badlo\n"
    "/websearch – internet search on/off\n"
    "/search <sawal> – live web search\n"
    "/ask <sawal> – group me pucho\n"
    "/imagine <idea> – AI image\n"
    "/speak [text] – text ko awaaz me\n"
    "/translate <language> <text>\n"
    "/summarize /explain /code /fix /rewrite /email /ideas /quiz /poem\n"
    "/export – chat history file\n"
    "/me – meri settings aur usage\n"
    "/about – bot ke bare me"
)
_HELP_HI = (
    "📖 कमांड\n\n"
    "💬 बस मैसेज लिखिए: टेक्स्ट, फोटो, वॉइस या PDF/फ़ाइल भेजिए।\n\n"
    "/new – नई चैट (मेमोरी साफ़)\n"
    "/language – भाषा बदलिए\n"
    "/persona – स्टाइल बदलिए (दोस्त, टीचर, कोडर...)\n"
    "/setpersona <टेक्स्ट> – अपना कस्टम स्टाइल\n"
    "/model – AI मॉडल बदलिए\n"
    "/websearch – इंटरनेट सर्च चालू/बंद\n"
    "/search <सवाल> – लाइव वेब सर्च\n"
    "/ask <सवाल> – ग्रुप में पूछिए\n"
    "/imagine <आइडिया> – AI इमेज\n"
    "/speak [टेक्स्ट] – टेक्स्ट को आवाज़ में\n"
    "/translate <भाषा> <टेक्स्ट>\n"
    "/summarize /explain /code /fix /rewrite /email /ideas /quiz /poem\n"
    "/export – चैट हिस्ट्री फ़ाइल\n"
    "/me – मेरी सेटिंग और उपयोग\n"
    "/about – बॉट के बारे में"
)
_HELP_EN = (
    "📖 Commands\n\n"
    "💬 Just type: send text, a photo, a voice note or a PDF/file.\n\n"
    "/new – new chat (clears memory)\n"
    "/language – change language\n"
    "/persona – change style (friend, teacher, coder...)\n"
    "/setpersona <text> – your own custom style\n"
    "/model – switch AI model\n"
    "/websearch – internet search on/off\n"
    "/search <question> – live web search\n"
    "/ask <question> – ask in groups\n"
    "/imagine <idea> – AI image\n"
    "/speak [text] – text to speech\n"
    "/translate <language> <text>\n"
    "/summarize /explain /code /fix /rewrite /email /ideas /quiz /poem\n"
    "/export – chat history file\n"
    "/me – my settings and usage\n"
    "/about – about this bot"
)

T = {
    "hg": {
        "welcome": "👋 Namaste {name}! Main {bot} hu, tumhara AI assistant.\n\nKuch bhi pucho: padhai, coding, writing, advice ya bas gup-shup. Photo, voice message aur PDF bhi bhej sakte ho.\n\nSaare commands ke liye /help dabao.",
        "lang_set": "✅ Bhasha set: Hinglish",
        "help": _HELP_HG,
        "new_chat": "🧹 Nayi chat shuru! Purani baatein bhool gaya.",
        "limit": "⛔ Aaj ki limit ({n} messages) khatam ho gayi. Kal phir milte hain!",
        "slow": "⏳ Thoda dheere, ek second ruko.",
        "err_busy": "😅 AI abhi bahut busy hai (limit/server). Thodi der baad try karo.",
        "err_blocked": "🚫 Is request ka jawab main nahi de sakta. Kuch aur pucho.",
        "err_config": "⚙️ Bot ki setting me dikkat hai (API key/model). Admin ko batao.",
        "err_generic": "❌ Kuch gadbad ho gayi. Dobara try karo.",
        "need_text": "ℹ️ Text likho ya kisi message ko reply karo.\nExample: {usage}",
        "persona_title": "🎭 Style chuno (abhi: {p}):",
        "persona_set": "✅ Persona: {p}",
        "custom_hint": "✍️ Apna style likho:\n/setpersona <description>\nExample: /setpersona Tum mere mazakiya bade bhai ho",
        "custom_saved": "✅ Custom persona save ho gaya.",
        "regen_na": "Ab regenerate nahi ho sakta.",
        "imagine_wait": "🎨 Image ban rahi hai...",
        "imagine_fail": "❌ Image nahi ban payi, thodi der baad try karo.",
        "speak_fail": "❌ Awaaz nahi ban payi.",
        "file_big": "⚠️ File bahut badi hai (10 MB tak).",
        "file_bad": "⚠️ Ye file type supported nahi hai. PDF, photo ya text/code file bhejo.",
        "websearch_on": "🌐 Web search ON: ab taaza jankari ke liye internet use hoga.",
        "websearch_off": "🌐 Web search OFF.",
        "model_title": "🤖 Model chuno (abhi: {m}):",
        "model_set": "✅ Model: {m}",
        "no_history": "Abhi koi chat history nahi hai.",
        "me": "👤 Meri settings\nBhasha: {lang}\nStyle: {persona}\nModel: {model}\nWeb search: {search}\nAaj ke messages: {used}/{limit}\nKul messages: {total}",
        "about": "🤖 {bot}: Google Gemini se chalne wala AI assistant. Sawal-jawab, coding, writing, translation, photo/PDF/voice samajhna aur bahut kuch.",
    },
    "hi": {
        "welcome": "👋 नमस्ते {name}! मैं {bot} हूँ, आपका AI असिस्टेंट।\n\nकुछ भी पूछिए: पढ़ाई, कोडिंग, लिखाई, सलाह या बस गपशप। फोटो, वॉइस मैसेज और PDF भी भेज सकते हैं।\n\nसारे कमांड देखने के लिए /help दबाइए।",
        "lang_set": "✅ भाषा सेट: हिन्दी",
        "help": _HELP_HI,
        "new_chat": "🧹 नई चैट शुरू! पुरानी बातें भूल गया।",
        "limit": "⛔ आज की लिमिट ({n} मैसेज) पूरी हो गई। कल फिर मिलते हैं!",
        "slow": "⏳ थोड़ा धीरे, एक सेकंड रुकिए।",
        "err_busy": "😅 AI अभी बहुत व्यस्त है (लिमिट/सर्वर)। कुछ देर बाद फिर कोशिश कीजिए।",
        "err_blocked": "🚫 इस अनुरोध का जवाब मैं नहीं दे सकता। कुछ और पूछिए।",
        "err_config": "⚙️ बॉट की सेटिंग में दिक्कत है (API key/मॉडल)। एडमिन को बताइए।",
        "err_generic": "❌ कुछ गड़बड़ हो गई। दोबारा कोशिश कीजिए।",
        "need_text": "ℹ️ टेक्स्ट लिखिए या किसी मैसेज को रिप्लाई कीजिए।\nउदाहरण: {usage}",
        "persona_title": "🎭 स्टाइल चुनिए (अभी: {p}):",
        "persona_set": "✅ पर्सोना: {p}",
        "custom_hint": "✍️ अपना स्टाइल लिखिए:\n/setpersona <विवरण>\nउदाहरण: /setpersona तुम मेरे मज़ाकिया बड़े भाई हो",
        "custom_saved": "✅ कस्टम पर्सोना सेव हो गया।",
        "regen_na": "अब रीजनरेट नहीं हो सकता।",
        "imagine_wait": "🎨 इमेज बन रही है...",
        "imagine_fail": "❌ इमेज नहीं बन पाई, थोड़ी देर बाद कोशिश कीजिए।",
        "speak_fail": "❌ आवाज़ नहीं बन पाई।",
        "file_big": "⚠️ फ़ाइल बहुत बड़ी है (10 MB तक)।",
        "file_bad": "⚠️ यह फ़ाइल टाइप सपोर्टेड नहीं है। PDF, फोटो या टेक्स्ट/कोड फ़ाइल भेजिए।",
        "websearch_on": "🌐 वेब सर्च चालू: अब ताज़ा जानकारी के लिए इंटरनेट इस्तेमाल होगा।",
        "websearch_off": "🌐 वेब सर्च बंद।",
        "model_title": "🤖 मॉडल चुनिए (अभी: {m}):",
        "model_set": "✅ मॉडल: {m}",
        "no_history": "अभी कोई चैट हिस्ट्री नहीं है।",
        "me": "👤 मेरी सेटिंग\nभाषा: {lang}\nस्टाइल: {persona}\nमॉडल: {model}\nवेब सर्च: {search}\nआज के मैसेज: {used}/{limit}\nकुल मैसेज: {total}",
        "about": "🤖 {bot}: Google Gemini से चलने वाला AI असिस्टेंट। सवाल-जवाब, कोडिंग, लिखाई, अनुवाद, फोटो/PDF/वॉइस समझना और बहुत कुछ।",
    },
    "en": {
        "welcome": "👋 Hi {name}! I'm {bot}, your AI assistant.\n\nAsk me anything: study help, coding, writing, advice or just a chat. You can also send photos, voice notes and PDFs.\n\nPress /help to see all commands.",
        "lang_set": "✅ Language set: English",
        "help": _HELP_EN,
        "new_chat": "🧹 New chat started! I've forgotten the earlier conversation.",
        "limit": "⛔ You've reached today's limit ({n} messages). See you tomorrow!",
        "slow": "⏳ Easy there, give me a second.",
        "err_busy": "😅 The AI is very busy right now (quota/server). Please try again in a bit.",
        "err_blocked": "🚫 I can't help with that request. Try asking something else.",
        "err_config": "⚙️ There's a problem with the bot setup (API key/model). Please tell the admin.",
        "err_generic": "❌ Something went wrong. Please try again.",
        "need_text": "ℹ️ Type some text or reply to a message.\nExample: {usage}",
        "persona_title": "🎭 Pick a style (now: {p}):",
        "persona_set": "✅ Persona: {p}",
        "custom_hint": "✍️ Write your own style:\n/setpersona <description>\nExample: /setpersona You are my funny older brother",
        "custom_saved": "✅ Custom persona saved.",
        "regen_na": "Can't regenerate this one anymore.",
        "imagine_wait": "🎨 Creating your image...",
        "imagine_fail": "❌ Couldn't create the image, please try again later.",
        "speak_fail": "❌ Couldn't create the audio.",
        "file_big": "⚠️ File is too large (max 10 MB).",
        "file_bad": "⚠️ This file type isn't supported. Send a PDF, photo or text/code file.",
        "websearch_on": "🌐 Web search ON: I'll use the internet for fresh information.",
        "websearch_off": "🌐 Web search OFF.",
        "model_title": "🤖 Pick a model (now: {m}):",
        "model_set": "✅ Model: {m}",
        "no_history": "No chat history yet.",
        "me": "👤 My settings\nLanguage: {lang}\nStyle: {persona}\nModel: {model}\nWeb search: {search}\nMessages today: {used}/{limit}\nTotal messages: {total}",
        "about": "🤖 {bot}: an AI assistant powered by Google Gemini. Q&A, coding, writing, translation, understanding photos/PDFs/voice and more.",
    },
}
