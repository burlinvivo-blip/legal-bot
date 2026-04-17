from __future__ import annotations

from aiogram import Router
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, ReplyKeyboardRemove
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import get_settings
from app.database import crud
from app.database.models import User, UserRole
from app.keyboards.admin_kb import admin_main_menu
from app.keyboards.client_kb import client_main_menu, registration_phone_keyboard
from app.states.application_states import RegistrationStates

router = Router()


def is_staff(user: User | None) -> bool:
    return user is not None and user.role in {
        UserRole.ADMIN.value,
        UserRole.SUPERADMIN.value,
        UserRole.LAWYER.value,
        UserRole.OPERATOR.value,
        UserRole.ACCOUNTANT.value,
    }


def get_role_for_telegram_id(telegram_id: int, current_user: User | None) -> str:
    settings = get_settings()
    if telegram_id in settings.admin_ids:
        return UserRole.ADMIN.value
    if current_user:
        return current_user.role
    return UserRole.CLIENT.value


async def ensure_user_role(
    session_factory: async_sessionmaker[AsyncSession],
    message: Message,
    current_user: User | None,
) -> User | None:
    async with session_factory() as session:
        role = get_role_for_telegram_id(message.from_user.id, current_user)
        user = await crud.create_or_update_user(
            session,
            telegram_id=message.from_user.id,
            full_name=current_user.full_name if current_user else None,
            phone=current_user.phone if current_user else None,
            iin=current_user.iin if current_user else None,
            city=current_user.city if current_user else None,
            role=role,
        )
        return user


async def show_main_menu(message: Message, current_user: User | None) -> None:
    if is_staff(current_user):
        await message.answer(
            "Добро пожаловать в рабочий кабинет сотрудника. Выберите действие.",
            reply_markup=admin_main_menu(),
        )
    else:
        await message.answer(
            "Добро пожаловать в юридический сервис. Выберите нужный раздел в меню ниже.",
            reply_markup=client_main_menu(),
        )


@router.message(CommandStart())
async def start_handler(
    message: Message,
    state: FSMContext,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await state.clear()

    current_user = await ensure_user_role(session_factory, message, current_user)

    if is_staff(current_user):
        await message.answer(
            "Здравствуйте. Доступ сотрудника подтвержден.",
            reply_markup=admin_main_menu(),
        )
        return

    if current_user and current_user.full_name and current_user.phone and current_user.city:
        await message.answer(
            "Здравствуйте. Ваш профиль уже зарегистрирован.",
            reply_markup=client_main_menu(),
        )
        return

    await message.answer(
        "Здравствуйте. Это официальный бот юридической компании.\n\n"
        "Чтобы мы могли корректно оформить обращения и сопровождать вас по делу, "
        "сначала заполните короткую анкету.",
        reply_markup=ReplyKeyboardRemove(),
    )
    await message.answer("Укажите ваше ФИО полностью.")
    await state.set_state(RegistrationStates.full_name)


@router.message(Command("cancel"))
@router.message(lambda message: message.text == "Отмена")
async def cancel_handler(message: Message, state: FSMContext, current_user: User | None) -> None:
    await state.clear()
    await show_main_menu(message, current_user)


@router.message(RegistrationStates.full_name)
async def registration_full_name(message: Message, state: FSMContext) -> None:
    if not message.text:
        await message.answer("Пожалуйста, отправьте ФИО текстом.")
        return
    await state.update_data(full_name=message.text.strip())
    await state.set_state(RegistrationStates.phone)
    await message.answer(
        "Укажите номер телефона. Можно отправить контактом кнопкой ниже.",
        reply_markup=registration_phone_keyboard(),
    )


@router.message(RegistrationStates.phone)
async def registration_phone(message: Message, state: FSMContext) -> None:
    phone = None
    if message.contact:
        phone = message.contact.phone_number
    elif message.text:
        phone = message.text.strip()

    if not phone:
        await message.answer("Не удалось определить номер. Отправьте его текстом или контактом.")
        return

    await state.update_data(phone=phone)
    await state.set_state(RegistrationStates.iin)
    await message.answer(
        "Укажите ИИН или другой идентификатор. Если пока не готовы сообщить, отправьте «Нет».",
        reply_markup=ReplyKeyboardRemove(),
    )


@router.message(RegistrationStates.iin)
async def registration_iin(message: Message, state: FSMContext) -> None:
    value = (message.text or "").strip()
    if not value:
        await message.answer("Пожалуйста, отправьте ИИН текстом или напишите «Нет».")
        return
    await state.update_data(iin=None if value.lower() == "нет" else value)
    await state.set_state(RegistrationStates.city)
    await message.answer("Укажите ваш город.")


@router.message(RegistrationStates.city)
async def registration_city(
    message: Message,
    state: FSMContext,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    city = (message.text or "").strip()
    if not city:
        await message.answer("Пожалуйста, укажите город текстом.")
        return

    data = await state.get_data()
    role = get_role_for_telegram_id(message.from_user.id, current_user)

    async with session_factory() as session:
        await crud.create_or_update_user(
            session,
            telegram_id=message.from_user.id,
            full_name=data["full_name"],
            phone=data["phone"],
            iin=data.get("iin"),
            city=city,
            role=role,
        )

    await state.clear()

    if role in {
        UserRole.ADMIN.value,
        UserRole.SUPERADMIN.value,
        UserRole.LAWYER.value,
        UserRole.OPERATOR.value,
        UserRole.ACCOUNTANT.value,
    }:
        await message.answer(
            "Профиль сотрудника успешно сохранен.",
            reply_markup=admin_main_menu(),
        )
        return

    await message.answer(
        "Профиль успешно сохранен. Теперь вы можете подать обращение, загрузить документы и получать статусы.",
        reply_markup=client_main_menu(),
    )


@router.message(lambda message: message.text == "Главное меню")
async def main_menu_handler(
    message: Message,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    current_user = await ensure_user_role(session_factory, message, current_user)
    await show_main_menu(message, current_user)
