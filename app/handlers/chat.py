import logging
import tempfile
import os

from aiogram import Router, F, Bot
from aiogram.types import Message, FSInputFile
from aiogram.enums import ChatAction

from app.models.database import (
    get_or_create_user, check_and_increment_usage,
    save_message,
)
from app.services.ai import generate_response, extract_facts
from app.services.voice import text_to_speech, speech_to_text, convert_ogg_to_wav
from app.personas import get_persona
from config.settings import settings

logger = logging.getLogger(__name__)
router = Router()


LIMIT_MESSAGES = {
    "en": "You've used all {limit} free messages today ✦\nUpgrade to premium for unlimited access.",
    "ru": "Ты использовал(а) все {limit} бесплатных сообщений на сегодня ✦\nПодпишись на премиум для безлимита.",
}


def get_limit_text(lang: str) -> str:
    template = LIMIT_MESSAGES.get(lang, LIMIT_MESSAGES["en"])
    return template.format(limit=settings.FREE_MESSAGES_PER_DAY)


@router.message(F.voice)
async def handle_voice(message: Message, bot: Bot):
    """Process voice messages: STT → AI → TTS → voice reply."""
    user = get_or_create_user(
        message.from_user.id,
        message.from_user.username,
        message.from_user.first_name,
    )

    # Check usage limits
    usage = check_and_increment_usage(message.from_user.id)
    if not usage["allowed"]:
        await message.answer(get_limit_text(user.get("language", "en")))
        return

    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)

    # Download and transcribe voice
    try:
        file = await bot.get_file(message.voice.file_id)
        ogg_path = tempfile.mktemp(suffix=".ogg")
        await bot.download_file(file.file_path, ogg_path)

        wav_path = await convert_ogg_to_wav(ogg_path)
        user_text = speech_to_text(wav_path)

        # Cleanup temp files
        for p in [ogg_path, wav_path]:
            if os.path.exists(p):
                os.remove(p)

        if not user_text:
            await message.answer("Couldn't understand the voice message. Try again?")
            return

    except Exception as e:
        logger.error(f"Voice processing error: {e}")
        await message.answer("Voice processing failed. Try sending a text message.")
        return

    # Process like text
    await _process_message(message, bot, user, user_text, reply_with_voice=True)


@router.message(F.text)
async def handle_text(message: Message, bot: Bot):
    """Process text messages."""
    if message.text.startswith("/"):
        return  # Skip commands

    user = get_or_create_user(
        message.from_user.id,
        message.from_user.username,
        message.from_user.first_name,
    )

    # Check usage limits
    usage = check_and_increment_usage(message.from_user.id)
    if not usage["allowed"]:
        await message.answer(get_limit_text(user.get("language", "en")))
        return

    await _process_message(message, bot, user, message.text, reply_with_voice=False)


async def _process_message(
    message: Message,
    bot: Bot,
    user: dict,
    user_text: str,
    reply_with_voice: bool = False,
):
    """Core message processing pipeline."""
    user_id = message.from_user.id
    persona_name = user.get("persona", "luna")
    persona = get_persona(persona_name)

    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)

    # Save user message
    save_message(user_id, "user", user_text)

    # Generate AI response
    ai_reply = generate_response(
        user_id=user_id,
        user_message=user_text,
        persona_name=persona_name,
        user_name=message.from_user.first_name,
    )

    # Save AI response
    save_message(user_id, "assistant", ai_reply)

    # Extract facts in background (fire and forget)
    try:
        extract_facts(user_id, user_text, ai_reply)
    except Exception:
        pass

    # Reply — voice or text
    if reply_with_voice and persona.get("voice_id"):
        await bot.send_chat_action(message.chat.id, ChatAction.RECORD_VOICE)
        audio_bytes = await text_to_speech(ai_reply, persona.get("voice_id"))

        if audio_bytes:
            voice_path = tempfile.mktemp(suffix=".mp3")
            with open(voice_path, "wb") as f:
                f.write(audio_bytes)
            try:
                await message.answer_voice(FSInputFile(voice_path))
                # Also send text for accessibility
                if len(ai_reply) > 100:
                    await message.answer(ai_reply)
            finally:
                os.remove(voice_path)
            return

    # Text reply (default)
    # Split long messages
    if len(ai_reply) > 4000:
        for i in range(0, len(ai_reply), 4000):
            await message.answer(ai_reply[i:i+4000])
    else:
        await message.answer(ai_reply)
