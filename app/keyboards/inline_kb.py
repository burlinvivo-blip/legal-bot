from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.config import APPLICATION_STATUS_TITLES, CATEGORY_TITLES


def categories_keyboard() -> InlineKeyboardMarkup:
    rows = []
    items = list(CATEGORY_TITLES.items())
    for i in range(0, len(items), 2):
        row = []
        for key, title in items[i:i + 2]:
            row.append(InlineKeyboardButton(text=title, callback_data=f"cat:{key}"))
        rows.append(row)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def priority_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Обычный", callback_data="priority:normal"),
                InlineKeyboardButton(text="Срочно", callback_data="priority:urgent"),
            ],
            [InlineKeyboardButton(text="Низкий", callback_data="priority:low")],
        ]
    )


def yes_no_keyboard(prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Да", callback_data=f"{prefix}:yes"),
                InlineKeyboardButton(text="Нет", callback_data=f"{prefix}:no"),
            ]
        ]
    )


def applications_keyboard(applications, prefix: str) -> InlineKeyboardMarkup:
    rows = []
    for app in applications:
        rows.append(
            [InlineKeyboardButton(
                text=f"{app.application_number} · {CATEGORY_TITLES.get(app.category, app.category)}",
                callback_data=f"{prefix}:{app.id}",
            )]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows or [[InlineKeyboardButton(text="Нет данных", callback_data="noop")]])


def faq_keyboard(faq_items) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=item.question[:60], callback_data=f"faq:{item.id}")]
        for item in faq_items
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows or [[InlineKeyboardButton(text="FAQ пуст", callback_data="noop")]])


def application_actions_keyboard(application_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Загрузить документы", callback_data=f"client_upload_doc:{application_id}"),
                InlineKeyboardButton(text="Получить реквизиты", callback_data=f"client_req:{application_id}"),
            ],
            [
                InlineKeyboardButton(text="Отправить чек", callback_data=f"client_receipt:{application_id}"),
            ],
        ]
    )


def admin_application_actions_keyboard(application_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Назначить", callback_data=f"admin_assign:{application_id}"),
                InlineKeyboardButton(text="Статус", callback_data=f"admin_status:{application_id}"),
            ],
            [
                InlineKeyboardButton(text="Документы", callback_data=f"admin_docs:{application_id}"),
                InlineKeyboardButton(text="Сообщение клиенту", callback_data=f"admin_msg:{application_id}"),
            ],
            [
                InlineKeyboardButton(text="Внутр. комментарий", callback_data=f"admin_comment:{application_id}"),
                InlineKeyboardButton(text="Реквизиты", callback_data=f"admin_send_req:{application_id}"),
            ],
            [
                InlineKeyboardButton(text="Подтвердить оплату", callback_data=f"admin_confirm_pay:{application_id}"),
            ],
            [
                InlineKeyboardButton(text="Открыть доступ", callback_data=f"admin_open_access:{application_id}"),
                InlineKeyboardButton(text="Закрыть доступ", callback_data=f"admin_close_access:{application_id}"),
            ],
        ]
    )


def statuses_keyboard(prefix: str = "admin_set_status") -> InlineKeyboardMarkup:
    rows = []
    for code, title in APPLICATION_STATUS_TITLES.items():
        rows.append([InlineKeyboardButton(text=title, callback_data=f"{prefix}:{code}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def assign_staff_keyboard(application_id: int, staff_users) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"{user.full_name or user.telegram_id} · {user.role}", callback_data=f"admin_assign_to:{application_id}:{user.id}")]
        for user in staff_users
    ]
    rows.append([InlineKeyboardButton(text="Снять ответственного", callback_data=f"admin_assign_to:{application_id}:0")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def status_filter_keyboard() -> InlineKeyboardMarkup:
    rows = []
    for code, title in APPLICATION_STATUS_TITLES.items():
        rows.append([InlineKeyboardButton(text=title, callback_data=f"admin_filter_status:{code}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def staff_roles_keyboard(prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Юрист", callback_data=f"{prefix}:lawyer"),
                InlineKeyboardButton(text="Оператор", callback_data=f"{prefix}:operator"),
            ],
            [
                InlineKeyboardButton(text="Бухгалтер", callback_data=f"{prefix}:accountant"),
                InlineKeyboardButton(text="Админ", callback_data=f"{prefix}:admin"),
            ],
            [InlineKeyboardButton(text="Суперадмин", callback_data=f"{prefix}:superadmin")],
        ]
    )


def requisites_categories_keyboard(prefix: str = "admin_req_cat") -> InlineKeyboardMarkup:
    rows = []
    for code, title in CATEGORY_TITLES.items():
        rows.append([InlineKeyboardButton(text=title, callback_data=f"{prefix}:{code}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def contact_options_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Задать вопрос", callback_data="contact:question")],
            [InlineKeyboardButton(text="Заказать звонок", callback_data="contact:call")],
        ]
    )
