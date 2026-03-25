import logging
import json

import anthropic

from config.settings import settings
from app.personas import get_persona
from app.models.database import get_history, get_facts, save_fact

logger = logging.getLogger(__name__)

client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

FACT_EXTRACTION_PROMPT = """Based on the conversation, extract any NEW personal facts about the user.
Facts are things like: name, age, location, job, hobbies, relationships, preferences, goals, mood patterns.
Return ONLY a JSON array of strings. If no new facts, return [].
Example: ["User's name is Alex", "User works in marketing", "User loves cats"]
Return ONLY the JSON array, nothing else."""


def generate_response(
    user_id: int,
    user_message: str,
    persona_name: str = "luna",
    user_name: str = None,
) -> str:
    """Generate AI response with full context."""

    persona = get_persona(persona_name)
    history = get_history(user_id)
    facts = get_facts(user_id)

    # Build system prompt with memory
    system = persona["system_prompt"]
    if user_name:
        system += f"\n\nThe person's name is {user_name}."
    if facts:
        system += "\n\nThings you know about this person:\n"
        system += "\n".join(f"- {f}" for f in facts[-20:])  # Last 20 facts

    # Build messages
    messages = []
    for msg in history:
        messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": user_message})

    try:
        response = client.messages.create(
            model=settings.AI_MODEL,
            max_tokens=settings.AI_MAX_TOKENS,
            system=system,
            messages=messages,
        )
        reply = response.content[0].text
        return reply
    except Exception as e:
        logger.error(f"AI error: {e}")
        return "Hmm, something went wrong. Try again? 🌙"


def extract_facts(user_id: int, user_message: str, ai_response: str):
    """Background fact extraction from conversation."""
    try:
        result = client.messages.create(
            model="claude-haiku-4-5-20251001",  # Cheap model for extraction
            max_tokens=300,
            system=FACT_EXTRACTION_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": f"User said: {user_message}\nAssistant replied: {ai_response}",
                }
            ],
        )
        text = result.content[0].text.strip()
        if text.startswith("["):
            facts = json.loads(text)
            for fact in facts:
                if isinstance(fact, str) and len(fact) > 3:
                    save_fact(user_id, fact)
                    logger.info(f"Saved fact for {user_id}: {fact}")
    except Exception as e:
        logger.debug(f"Fact extraction failed: {e}")
