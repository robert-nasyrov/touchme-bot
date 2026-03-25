import logging
import tempfile
import os

import httpx
import openai

from config.settings import settings

logger = logging.getLogger(__name__)

openai_client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)


async def text_to_speech(text: str, voice_id: str = None) -> bytes | None:
    """Convert text to speech via ElevenLabs API. Returns OGG bytes."""
    voice_id = voice_id or settings.ELEVENLABS_VOICE_ID
    if not voice_id or not settings.ELEVENLABS_API_KEY:
        logger.warning("ElevenLabs not configured")
        return None

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": settings.ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
    }
    payload = {
        "text": text[:5000],  # ElevenLabs limit
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75,
            "style": 0.3,
        },
        "output_format": "mp3_44100_128",
    }

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(url, json=payload, headers=headers)
            if response.status_code == 200:
                return response.content
            else:
                logger.error(f"ElevenLabs error {response.status_code}: {response.text}")
                return None
    except Exception as e:
        logger.error(f"ElevenLabs error: {e}")
        return None


def speech_to_text(audio_path: str) -> str | None:
    """Convert speech to text via OpenAI Whisper."""
    if not settings.OPENAI_API_KEY:
        logger.warning("OpenAI not configured for Whisper")
        return None

    try:
        with open(audio_path, "rb") as f:
            result = openai_client.audio.transcriptions.create(
                model="whisper-1",
                file=f,
                response_format="text",
            )
        return result.strip() if result else None
    except Exception as e:
        logger.error(f"Whisper error: {e}")
        return None


async def convert_ogg_to_wav(ogg_path: str) -> str:
    """Convert OGG voice message to WAV for Whisper."""
    wav_path = ogg_path.replace(".ogg", ".wav")
    # pydub handles the conversion
    from pydub import AudioSegment
    audio = AudioSegment.from_ogg(ogg_path)
    audio.export(wav_path, format="wav")
    return wav_path
