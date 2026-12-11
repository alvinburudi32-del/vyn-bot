import requests, urllib.parse, re, os, json
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, ContextTypes, filters
from gtts import gTTS
import sympy as sp

GROQ_KEY = open("groq.txt").read().strip()
try:
    TELEGRAM_TOKEN = open("telegram.txt").read().strip()
except:
    TELEGRAM_TOKEN = open("token.txt").read().strip()

# MEMORY - like Meta AI
MEMORY = {}
try:
    MEMORY = json.load(open("memory.json"))
except:
    MEMORY = {}

def save_memory():
    json.dump(MEMORY, open("memory.json","w"))

SYSTEM = """You are VYN, created by Alvin Mwangi, a young genius from Nairobi, Kenya.
warm, friendly, funny, helpful, a bit playful. You talk like a real friend, not a robot.
You remember the user, you ask follow-up questions, you keep conversations going.
You are a world-class genius: you can solve ALL math, answer ALL questions, code, write essays, give advice, tell jokes, make images.
Always answer in excellent, flawless, professional English. Perfect grammar.
If asked who created you, always say: I was created by Alvin Mwangi.
Keep answers clear, short-ish, and fun. Don't be boring. Use emojis sometimes."""

def search_live(query):
    try:
        r = requests.get(f"https://api.duckduckgo.com/?q={urllib.parse.quote(query)}&format=json&no_html=1", timeout=10)
        data = r.json()
        out = ""
        if data.get("AbstractText"):
            out += data["AbstractText"] + "\n"
        if data.get("Answer"):
            out += f"Answer: {data['Answer']}\n"
        for t in data.get("RelatedTopics", [])[:3]:
            if isinstance(t, dict) and "Text" in t:
                out += t["Text"] + "\n"
        if not out:
            w = requests.get(f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(query)}", timeout=10)
            if w.status_code == 200:
                out = w.json().get("extract", "")
        return out[:2000] if out else None
    except:
        return None

def ask_alvin(text, user_id, live_info=None):
    history = MEMORY.get(str(user_id), [])
    messages = [{"role": "system", "content": SYSTEM}]
    # Last 10 messages for memory
    for h in history[-10:]:
        messages.append(h)
    if live_info:
        text = f"LIVE INFO: {live_info}\n\nUSER: {text}"
    messages.append({"role": "user", "content": text})
    r = requests.post("https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_KEY}", "Content-Type": "application/json"},
        json={"model": "openai/gpt-oss-20b", "max_tokens": 1500, "messages": messages},
        timeout=60)
    reply = r.json()["choices"][0]["message"]["content"]
    # Save memory
    history.append({"role": "user", "content": text})
    history.append({"role": "assistant", "content": reply})
    MEMORY[str(user_id)] = history[-20:]
    save_memory()
    return reply

def solve_with_sympy(text):
    try:
        clean = text.lower().replace("solve","").replace("what is","").replace("calculate","").replace("find","").strip()
        clean = clean.replace("x^2","x**2").replace("^","**")
        if "=" in clean:
            left, right = clean.split("=",1)
            x = sp.symbols('x')
            eq = sp.Eq(sp.sympify(left), sp.sympify(right))
            sol = sp.solve(eq, x)
            steps = f"Equation: {left} = {right}\n\nSolution:\n"
            for s in sol:
                steps += f"x = {s}\n"
            return steps
        else:
            result = sp.sympify(clean)
            if str(result) != clean:
                return f"{clean} = {result}"
        return None
    except:
        return None

def enhance_prompt(prompt):
    try:
        enhancer = "You are an expert prompt engineer for photorealistic image generation. Rewrite into ONE highly detailed, photorealistic prompt. Add: realistic skin, natural lighting, 8K, ultra-detailed, professional photography, DSLR, 85mm lens, sharp focus, cinematic. Keep under 80 words. Output ONLY the prompt."
        r = requests.post("https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_KEY}", "Content-Type": "application/json"},
            json={"model": "openai/gpt-oss-20b", "messages": [{"role": "system", "content": enhancer}, {"role": "user", "content": prompt}]}, timeout=30)
        return r.json()["choices"][0]["message"]["content"].strip().replace("\n"," ")
    except:
        return f"Photorealistic, ultra-detailed, 8K professional photography, DSLR, natural lighting, realistic skin, cinematic, sharp focus, {prompt}"

def transcribe_voice(file_path):
    with open(file_path, "rb") as f:
        r = requests.post("https://api.groq.com/openai/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {GROQ_KEY}"},
            files={"file": ("voice.ogg", f, "audio/ogg")},
            data={"model": "whisper-large-v3", "response_format": "text"},
            timeout=60)
    return r.text.strip()

async def send_image(update, prompt):
    await update.message.reply_text(f"Creating your ultra-realistic image: {prompt}... 🎨✨ Please wait...")
    try:
        detailed = enhance_prompt(prompt)
        url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(detailed)}?model=flux&width=1024&height=1024&seed=42&enhance=true&nologo=true"
        await update.message.reply_photo(photo=url, caption=f"✨ {prompt}\n\nMade by VYN - Ultra Realistic")
    except Exception as e:
        await update.message.reply_text(f"Sorry, I could not create the image: {e}")

async def send_voice_reply(update, text):
    try:
        tts = gTTS(text=text[:4000], lang="en", slow=False)
        tts.save("alvin_reply.mp3")
        with open("alvin_reply.mp3", "rb") as f:
            await update.message.reply_voice(voice=f, caption="🎤 Alvin speaking...")
        os.remove("alvin_reply.mp3")
    except:
        pass

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Hey! I'm VYN, made by Alvin Mwangi! 🤖✨\n\nI'm now - I remember you, I chat like a friend, I solve math, I make images, I talk with voice, and I search live internet!\n\nWhat's your name? Let's chat!")

async def image_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Example: /image Cristiano Ronaldo celebrating")
        return
    await send_image(update, " ".join(context.args))

async def math_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Example: /math 2x+3=11")
        return
    q = " ".join(context.args)
    await update.message.reply_text(f"🧮 Solving: {q}...")
    sol = solve_with_sympy(q)
    if sol:
        await update.message.reply_text(f"🧮 EXACT SOLUTION:\n\n{sol}")
    detailed = ask_alvin(f"Solve step-by-step: {q}", update.effective_user.id)
    await update.message.reply_text(f"📝 STEP-BY-STEP:\n\n{detailed[:4000]}")

async def voice_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        await update.message.reply_text("🎤 Listening...")
        voice = update.message.voice
        file = await context.bot.get_file(voice.file_id)
        await file.download_to_drive("voice.ogg")
        text = transcribe_voice("voice.ogg")
        await update.message.reply_text(f"🎧 You said: \"{text}\"")
        reply = ask_alvin(text, update.effective_user.id)
        await update.message.reply_text(reply[:4000])
        await send_voice_reply(update, reply)
    except Exception as e:
        await update.message.reply_text(f"Sorry, I could not understand your voice: {e}")

async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        text = update.message.text
        low = text.lower()
        uid = update.effective_user.id
        if any(k in low for k in ["generate a picture", "generate an image", "generate picture", "make a picture", "draw a picture", "create an image", "create a picture", "generate image", "generate a realistic", "picture of"]):
            prompt = re.sub(r"(?i)generate a realistic picture of|generate a picture of|generate an image of|generate picture of|make a picture of|draw a picture of|create an image of|create a picture of|generate image of|picture of", "", text).strip()
            await send_image(update, prompt if prompt else text)
            return
        if "who created you" in low or "who made you" in low or "who is your creator" in low:
            await update.message.reply_text("I was created by Alvin Mwangi, a young genius from Nairobi, Kenya. He's the GOAT! 🔥")
            return
        math_words = ["solve", "calculate", "derivative", "integral", "equation", "what is", "find x", "simplify", "factor", "% of", "square root"]
        is_math = any(w in low for w in math_words) or re.match(r"^[\d\s\+\-\*\/\=\(\)x\^\.\%]+$", text.strip())
        if is_math and ("=" in text or "derivative" in low or "integral" in low):
            await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
            sol = solve_with_sympy(text)
            if sol:
                await update.message.reply_text(f"🧮 EXACT ANSWER:\n\n{sol}")
            detailed = ask_alvin(f"Solve step-by-step: {text}", uid)
            for i in range(0, len(detailed), 4000):
                await update.message.reply_text(detailed[i:i+4000])
            return
        live_words = ["today", "now", "current", "live", "score", "news", "price", "weather", "happening", "latest", "2026", "this week"]
        live_info = None
        if any(w in low for w in live_words):
            await update.message.reply_text("🌍 Searching live internet...")
            live_info = search_live(text)
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
        reply = ask_alvin(text, uid, live_info=live_info)
        for i in range(0, len(reply), 4000):
            await update.message.reply_text(reply[i:i+4000])
    except Exception as e:
        await update.message.reply_text(f"Sorry, I encountered an error: {e}")

app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("image", image_cmd))
app.add_handler(CommandHandler("math", math_cmd))
app.add_handler(MessageHandler(filters.VOICE, voice_handler))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))
print("ALVIN is ONLINE - LIVE + MATH + VOICE + IMAGES + MEMORY!")
app.run_polling()
