from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.database import crud
from app.keyboards.inline_kb import faq_keyboard

router = Router()


@router.message(F.text == "FAQ")
async def faq_menu(message: Message, session_factory: async_sessionmaker[AsyncSession]) -> None:
    async with session_factory() as session:
        faq_items = await crud.list_faq(session)

    if not faq_items:
        await message.answer("Раздел FAQ пока пуст.")
        return

    await message.answer("Выберите вопрос:", reply_markup=faq_keyboard(faq_items))


@router.callback_query(F.data.startswith("faq:"))
async def faq_item_view(callback: CallbackQuery, session_factory: async_sessionmaker[AsyncSession]) -> None:
    faq_id = int(callback.data.split(":")[1])
    async with session_factory() as session:
        faq_item = await crud.get_faq_by_id(session, faq_id)

    if not faq_item:
        await callback.answer("Ответ не найден.", show_alert=True)
        return

    await callback.message.answer(
        f"<b>{faq_item.question}</b>\n\n{faq_item.answer}"
    )
    await callback.answer()
