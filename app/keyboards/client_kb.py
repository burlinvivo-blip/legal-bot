from __future__ import annotations

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


def client_main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Подать заявку"), KeyboardButton(text="Мои обращения")],
            [KeyboardButton(text="Узнать статус"), KeyboardButton(text="Загрузить документы")],
            [KeyboardButton(text="Отправить чек"), KeyboardButton(text="Получить реквизиты")],
            [KeyboardButton(text="Связаться с юристом"), KeyboardButton(text="FAQ")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выберите действие",
    )


def registration_phone_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Отправить номер телефона", request_contact=True)],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def contact_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Задать вопрос"), KeyboardButton(text="Заказать обратный звонок")],
            [KeyboardButton(text="Главное меню")],
        ],
        resize_keyboard=True,
    )


def finish_upload_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Готово")]],
        resize_keyboard=True,
        one_time_keyboard=False,
    )


def cancel_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Отмена")]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
