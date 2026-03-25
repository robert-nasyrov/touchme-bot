import logging

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart, Command
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.models.database import (
    get_or_create_user, clear_history, update_user_persona, get_stats,
)
from app.personas import get_persona, get_persona_names, get_persona_list_text, PERSONAS
from config.settings import settings

logger = logging.getLogger(__name__)
router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message):
    user = get_or_create_user(
        message.from_user.id,
        message.from_user.username,
        message.from_user.first_name,
    )
    persona = get_persona(user["persona"])
    name = message.from_user.first_name or "there"

    await message.answer(
        f"Hey {name} ✦\n\n"
        f"I'm {persona['name']} — {persona['tagline'].lower()}.\n\n"
        f"Just text me. Voice messages work too.\n\n"
        f"Commands:\n"
        f"/persona — switch character\n"
        f"/voice — toggle voice replies\n"
        f"/reset — clear our history\n"
    )


@router.message(Command("persona"))
async def cmd_persona(message: Message):
    builder = InlineKeyboardBuilder()
    for key, p in PERSONAS.items():
        builder.button(text=f"✦ {p['name']}", callback_data=f"persona:{key}")
    builder.adjust(1)

    await message.answer(
        "Choose your companion:\n\n" + get_persona_list_text(),
        reply_markup=builder.as_markup(),
    )


@router.callback_query(F.data.startswith("persona:"))
async def on_persona_select(callback: CallbackQuery):
    persona_name = callback.data.split(":")[1]
    if persona_name not in get_persona_names():
        await callback.answer("Unknown persona")
        return

    update_user_persona(callback.from_user.id, persona_name)
    clear_history(callback.from_user.id)
    persona = get_persona(persona_name)

    await callback.message.edit_text(
        f"Switched to {persona['name']} ✦\n"
        f"{persona['tagline']}\n\n"
        f"History cleared — fresh start."
    )
    await callback.answer()


@router.message(Command("reset"))
async def cmd_reset(message: Message):
    clear_history(message.from_user.id)
    await message.answer("History cleared ✦ Let's start fresh.")


@router.message(Command("stats"))
async def cmd_stats(message: Message):
    if message.from_user.id != settings.ADMIN_ID:
        return
    s = get_stats()
    await message.answer(
        f"📊 Stats:\n"
        f"Users: {s['total_users']}\n"
        f"Active today: {s['active_today']}\n"
        f"Premium: {s['premium_users']}\n"
        f"Messages: {s['total_messages']}"
    )
