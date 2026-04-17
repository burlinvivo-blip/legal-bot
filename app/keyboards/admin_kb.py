from __future__ import annotations

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


def admin_main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Новые заявки"), KeyboardButton(text="Заявки по статусу")],
            [KeyboardButton(text="Все заявки"), KeyboardButton(text="Платежи")],
            [KeyboardButton(text="Управление сотрудниками"), KeyboardButton(text="Реквизиты")],
            [KeyboardButton(text="Добавить FAQ"), KeyboardButton(text="Логи")],
            [KeyboardButton(text="Главное меню")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выберите действие сотрудника",
    )
