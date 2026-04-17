from __future__ import annotations

from app.config import CATEGORY_TITLES, PAYMENT_STATUS_TITLES
from app.database import crud
from app.database.models import Application, Payment, PaymentRequisite


def format_requisites_text(application: Application, requisite: PaymentRequisite) -> str:
    return (
        f"<b>Реквизиты для оплаты</b>\n"
        f"Обращение: {application.application_number}\n"
        f"Услуга: {requisite.service_name}\n"
        f"Категория: {CATEGORY_TITLES.get(application.category, application.category)}\n"
        f"Сумма: <b>{requisite.amount} ₸</b>\n\n"
        f"Получатель: {requisite.recipient_name}\n"
        f"Банк: {requisite.bank_name}\n"
        f"IBAN: <code>{requisite.iban}</code>\n"
        f"Счет / телефон: <code>{requisite.account_number or '—'}</code>\n"
        f"БИК: <code>{requisite.bik or '—'}</code>\n"
        f"Назначение платежа: {requisite.payment_purpose}\n\n"
        f"{requisite.instruction}"
    )


def format_payment_card(payment: Payment) -> str:
    app = payment.application
    client_name = app.user.full_name if app and app.user else "Не указан"
    return (
        f"<b>Платеж по обращению {app.application_number if app else payment.application_id}</b>\n"
        f"Клиент: {client_name}\n"
        f"Сумма: {payment.amount} ₸\n"
        f"Статус оплаты: {PAYMENT_STATUS_TITLES.get(payment.payment_status, payment.payment_status)}\n"
        f"Чек: {'получен' if payment.receipt_file_id else 'не загружен'}"
    )
