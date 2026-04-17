from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from dotenv import load_dotenv

load_dotenv()


CATEGORY_TITLES: dict[str, str] = {
    "alimony": "Алименты",
    "administrative": "Административное дело",
    "debts": "Штрафы и долги",
    "banking": "Банковские вопросы",
    "access": "Блокировка / ограничение доступа",
    "consultation": "Консультация юриста",
    "other": "Другое",
}

CATEGORY_QUESTIONNAIRES: dict[str, list[str]] = {
    "alimony": [
        "Укажите ваш статус по делу: истец, ответчик или представитель.",
        "Есть ли решение суда или исполнительный документ?",
        "Имеется ли задолженность по алиментам? Если да, укажите ориентировочную сумму.",
        "Что требуется: консультация, подготовка документов или полное сопровождение?",
    ],
    "administrative": [
        "Укажите статью или кратко опишите состав административного правонарушения.",
        "Есть ли протокол, постановление или иные материалы?",
        "Назначено ли заседание или срок обжалования уже идет?",
        "Что требуется: защита, жалоба, консультация или сопровождение?",
    ],
    "debts": [
        "Опишите, о каких задолженностях или штрафах идет речь.",
        "Есть ли постановление, исполнительное производство или уведомление от судебного исполнителя?",
        "Укажите примерную сумму задолженности.",
        "Что требуется: консультация, оспаривание, реструктуризация или полное сопровождение?",
    ],
    "banking": [
        "Укажите банк или финансовую организацию.",
        "Кратко опишите проблему: блокировка, отказ, долг, спорная операция и т.д.",
        "Есть ли официальный ответ банка, выписка или иные документы?",
        "Что требуется: консультация, претензия, разблокировка или сопровождение?",
    ],
    "access": [
        "Укажите, доступ к какому банковскому продукту или сервису требуется открыть / закрыть.",
        "В каком банке или сервисе возник вопрос?",
        "Есть ли уведомление, отказ или иные подтверждающие документы?",
        "Что требуется: открытие доступа, снятие ограничения, консультация или сопровождение?",
    ],
    "consultation": [
        "Кратко опишите юридический вопрос.",
        "Есть ли срок, до которого нужно подготовить позицию или документы?",
        "Есть ли документы, которые уже можно направить на проверку?",
        "Что ожидаете по итогу консультации?",
    ],
    "other": [
        "Опишите суть вашего вопроса.",
        "Какие документы уже есть на руках?",
        "Есть ли сроки или срочные ограничения?",
        "Какой результат вы хотите получить?",
    ],
}

PRIORITY_TITLES: dict[str, str] = {
    "low": "Низкий",
    "normal": "Обычный",
    "urgent": "Срочно",
}

APPLICATION_STATUS_TITLES: dict[str, str] = {
    "new": "Новая",
    "on_review": "На проверке",
    "waiting_documents": "Ждем документы",
    "waiting_payment": "Ждем оплату",
    "payment_check": "Проверка оплаты",
    "in_work": "В работе",
    "completed": "Завершено",
    "rejected": "Отказано",
}

PAYMENT_STATUS_TITLES: dict[str, str] = {
    "not_required": "Не требуется",
    "awaiting_receipt": "Ожидается чек",
    "under_review": "Проверка бухгалтером",
    "confirmed": "Подтверждено",
    "rejected": "Отклонено",
}

DEFAULT_FAQ: list[dict[str, str]] = [
    {
        "question": "Какие документы нужны для подачи обращения?",
        "answer": "Обычно требуются удостоверение личности, имеющиеся судебные или банковские документы, постановления, переписка и иные материалы по делу. Точный список зависит от категории обращения.",
    },
    {
        "question": "Как оплатить услуги?",
        "answer": "Выберите обращение и нажмите «Получить реквизиты». После оплаты направьте чек через кнопку «Отправить чек».",
    },
    {
        "question": "Как узнать статус обращения?",
        "answer": "Откройте раздел «Мои обращения» или «Узнать статус». По каждому обращению будет показан текущий этап работы.",
    },
    {
        "question": "Сколько длится рассмотрение?",
        "answer": "Первичная проверка обращения обычно занимает от 15 минут до 1 рабочего дня. Срок ведения дела зависит от категории и объема документов.",
    },
    {
        "question": "Как связаться с сотрудником?",
        "answer": "В главном меню нажмите «Связаться с юристом», затем выберите удобный вариант: вопрос в чат или обратный звонок.",
    },
]

DEFAULT_REQUISITES: dict[str, dict[str, Any]] = {
    "alimony": {"service_name": "Юридическая помощь по алиментам", "amount": 25000},
    "administrative": {"service_name": "Сопровождение по административному делу", "amount": 30000},
    "debts": {"service_name": "Сопровождение по долгам и штрафам", "amount": 22000},
    "banking": {"service_name": "Юридическая помощь по банковому вопросу", "amount": 28000},
    "access": {"service_name": "Работа по доступам и ограничениям", "amount": 26000},
    "consultation": {"service_name": "Юридическая консультация", "amount": 15000},
    "other": {"service_name": "Юридическая услуга", "amount": 20000},
}


def _parse_admin_ids(value: str | None) -> list[int]:
    if not value:
        return []
    result: list[int] = []
    for item in value.split(","):
        item = item.strip()
        if not item:
            continue
        try:
            result.append(int(item))
        except ValueError:
            continue
    return result


@dataclass(slots=True)
class Settings:
    bot_token: str
    database_url: str
    admin_ids: list[int] = field(default_factory=list)
    support_username: str = "legal_company_support"
    payment_recipient: str = "ТОО Юридическая компания"
    payment_bank: str = "Kaspi Bank"
    payment_iban: str = "KZ000000000000000000"
    payment_account: str = "870700000000"
    payment_bik: str = "CASPKZKA"
    log_level: str = "INFO"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def safe_support_link(self) -> str:
        return f"@{self.support_username.lstrip('@')}"

    @classmethod
    def from_env(cls) -> "Settings":
        bot_token = os.getenv("BOT_TOKEN", "").strip()
        if not bot_token:
            raise RuntimeError("BOT_TOKEN не найден в .env")
        return cls(
            bot_token=bot_token,
            database_url=os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./legal_bot.db").strip(),
            admin_ids=_parse_admin_ids(os.getenv("ADMIN_IDS")),
            support_username=os.getenv("SUPPORT_USERNAME", "legal_company_support").strip(),
            payment_recipient=os.getenv("PAYMENT_RECIPIENT", "ТОО Юридическая компания").strip(),
            payment_bank=os.getenv("PAYMENT_BANK", "Kaspi Bank").strip(),
            payment_iban=os.getenv("PAYMENT_IBAN", "KZ000000000000000000").strip(),
            payment_account=os.getenv("PAYMENT_ACCOUNT", "870700000000").strip(),
            payment_bik=os.getenv("PAYMENT_BIK", "CASPKZKA").strip(),
            log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.from_env()
