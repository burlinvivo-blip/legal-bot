from __future__ import annotations

from app.config import APPLICATION_STATUS_TITLES, CATEGORY_TITLES, PRIORITY_TITLES
from app.database.models import Application, PaymentStatus
from app.database import crud


def format_application_card(application: Application) -> str:
    assignee = application.assignee.full_name if application.assignee and application.assignee.full_name else "Не назначен"
    created_at = application.created_at.strftime("%d.%m.%Y %H:%M") if application.created_at else "—"
    category_title = CATEGORY_TITLES.get(application.category, application.category)
    status_title = APPLICATION_STATUS_TITLES.get(application.status, application.status)
    priority_title = PRIORITY_TITLES.get(application.priority, application.priority)
    lines = [
        f"<b>Карточка обращения {application.application_number or f'#{application.id}'}</b>",
        f"Категория: {category_title}",
        f"Статус: <b>{status_title}</b>",
        f"Срочность: {priority_title}",
        f"Клиент: {application.user.full_name or 'Не указано'}",
        f"Телефон: {application.user.phone or 'Не указан'}",
        f"Город: {application.user.city or 'Не указан'}",
        f"Ответственный: {assignee}",
        f"Создано: {created_at}",
        "",
        "<b>Описание:</b>",
        application.description,
    ]
    if application.extra_data:
        lines.extend(["", "<b>Уточняющие ответы:</b>", application.extra_data])
    if application.documents:
        lines.extend(["", f"Документы: {len(application.documents)} шт."])
    if application.payments:
        payment = application.payments[0]
        lines.extend(["", f"Платеж: {payment.amount} ₸ / {payment.payment_status}"])
    return "\n".join(lines)


async def append_audit(
    session,
    *,
    actor_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int | None = None,
    details: str | None = None,
) -> None:
    await crud.add_audit_log(
        session,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
    )
