from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.database import crud
from app.database.models import User, UserRole
from app.handlers.start import show_main_menu
from app.keyboards.client_kb import contact_menu
from app.keyboards.inline_kb import (
    application_actions_keyboard,
    applications_keyboard,
    contact_options_keyboard,
)
from app.services.application_service import format_application_card
from app.services.notification_service import notify_roles
from app.states.application_states import ContactStates

router = Router()


@router.message(F.text == "Мои обращения")
@router.message(F.text == "Узнать статус")
async def my_applications_handler(
    message: Message,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if current_user is None:
        await message.answer("Сначала пройдите регистрацию через /start.")
        return

    async with session_factory() as session:
        applications = await crud.list_user_applications(session, current_user.id)

    if not applications:
        await message.answer("У вас пока нет зарегистрированных обращений.")
        return

    await message.answer(
        "Ваши обращения:",
        reply_markup=applications_keyboard(applications, "client_view_app"),
    )


@router.callback_query(F.data.startswith("client_view_app:"))
async def show_user_application_card(
    callback: CallbackQuery,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    application_id = int(callback.data.split(":")[1])
    async with session_factory() as session:
        application = await crud.get_application_by_id(session, application_id, with_related=True)

    if not application:
        await callback.answer("Обращение не найдено.", show_alert=True)
        return

    await callback.message.answer(
        format_application_card(application),
        reply_markup=application_actions_keyboard(application.id),
    )
    await callback.answer()


@router.message(F.text == "Связаться с юристом")
async def contact_lawyer_menu(message: Message) -> None:
    await message.answer(
        "Выберите удобный способ связи.",
        reply_markup=contact_menu(),
    )


@router.message(F.text == "Задать вопрос")
async def ask_question_start(message: Message, state: FSMContext) -> None:
    await state.set_state(ContactStates.waiting_question)
    await message.answer(
        "Опишите ваш вопрос одним сообщением. Сотрудник получит уведомление и ответит вам в рабочее время."
    )


@router.message(ContactStates.waiting_question)
async def ask_question_finish(
    message: Message,
    state: FSMContext,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
    settings,
    bot,
) -> None:
    text = (message.text or "").strip()
    if not text:
        await message.answer("Пожалуйста, отправьте вопрос текстом.")
        return

    full_name = current_user.full_name if current_user and current_user.full_name else "Клиент"
    notify_text = (
        "<b>Новый вопрос от клиента</b>\n"
        f"Клиент: {full_name}\n"
        f"Telegram ID: <code>{message.from_user.id}</code>\n"
        f"Текст: {text}"
    )
    await notify_roles(
        bot,
        session_factory,
        text=notify_text,
        roles=[UserRole.LAWYER.value, UserRole.OPERATOR.value, UserRole.ADMIN.value, UserRole.SUPERADMIN.value],
        extra_ids=settings.admin_ids,
    )
    await state.clear()
    await message.answer("Ваш вопрос принят. Сотрудник свяжется с вами.", reply_markup=contact_menu())


@router.message(F.text == "Заказать обратный звонок")
async def call_request_start(message: Message, state: FSMContext) -> None:
    await state.set_state(ContactStates.waiting_call_request)
    await message.answer("Укажите удобное время для звонка и кратко опишите вопрос.")


@router.message(ContactStates.waiting_call_request)
async def call_request_finish(
    message: Message,
    state: FSMContext,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
    settings,
    bot,
) -> None:
    text = (message.text or "").strip()
    if not text:
        await message.answer("Пожалуйста, укажите желаемое время и короткий комментарий.")
        return

    full_name = current_user.full_name if current_user and current_user.full_name else "Клиент"
    phone = current_user.phone if current_user and current_user.phone else "не указан"
    notify_text = (
        "<b>Запрос на обратный звонок</b>\n"
        f"Клиент: {full_name}\n"
        f"Телефон: {phone}\n"
        f"Telegram ID: <code>{message.from_user.id}</code>\n"
        f"Комментарий: {text}"
    )
    await notify_roles(
        bot,
        session_factory,
        text=notify_text,
        roles=[UserRole.LAWYER.value, UserRole.OPERATOR.value, UserRole.ADMIN.value, UserRole.SUPERADMIN.value],
        extra_ids=settings.admin_ids,
    )
    await state.clear()
    await message.answer("Запрос передан сотруднику. С вами свяжутся в указанное время.", reply_markup=contact_menu())


@router.callback_query(F.data == "contact:question")
async def contact_question_callback(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ContactStates.waiting_question)
    await callback.message.answer("Опишите ваш вопрос одним сообщением.")
    await callback.answer()


@router.callback_query(F.data == "contact:call")
async def contact_call_callback(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ContactStates.waiting_call_request)
    await callback.message.answer("Укажите удобное время для звонка и коротко опишите вопрос.")
    await callback.answer()
