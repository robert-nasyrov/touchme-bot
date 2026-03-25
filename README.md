# TOUCH.ME — AI Companion Bot (MVP)

Sensory-AI companion platform. Multiple AI personas with memory, voice, and personality.

## Architecture

```
main.py                    → Entry point
config/settings.py         → Environment config
app/
  personas.py              → Character definitions (Luna, Kai, Aria)
  handlers/
    commands.py            → /start, /persona, /reset, /stats
    chat.py                → Text + voice message processing
  services/
    ai.py                  → Claude API + memory + fact extraction
    voice.py               → ElevenLabs TTS + Whisper STT
  models/
    database.py            → PostgreSQL (users, messages, facts)
```

## Stack

- **Bot**: aiogram 3.12
- **AI brain**: Claude API (Sonnet)
- **Voice out**: ElevenLabs (multilingual v2)
- **Voice in**: OpenAI Whisper
- **Memory**: PostgreSQL (conversation history + extracted facts)
- **Deploy**: Railway

## Quick Start

```bash
# 1. Clone
git clone https://github.com/YOUR_USER/touchme-bot.git
cd touchme-bot

# 2. Install
pip install -r requirements.txt

# 3. Configure
cp .env.example .env
# Fill in your API keys

# 4. Run
python main.py
```

## Deploy to Railway

```bash
# From project folder:
railway init
railway add --plugin postgresql
railway up
```

Set env variables in Railway dashboard.

## Features (MVP)

- [x] 3 AI personas (Luna, Kai, Aria) — switchable
- [x] Conversation memory (PostgreSQL)
- [x] Auto fact extraction (learns about user)
- [x] Voice messages in → Whisper transcription
- [x] Voice messages out → ElevenLabs TTS
- [x] Multilingual (auto-detect)
- [x] Free tier + usage limits
- [x] Admin stats

## Next Steps

- [ ] Stripe payments (premium subscriptions)
- [ ] Web interface
- [ ] Video avatar (HeyGen/D-ID API)
- [ ] Creator platform (custom personas)
