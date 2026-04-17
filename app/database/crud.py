from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable, Sequence

from sqlalchemy import Select, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import CATEGORY_TITLES, DEFAULT_FAQ, DEFAULT_REQUISITES, Settings
from app.database.models import (
    AccessStatus,
    Application,
    ApplicationStatus,
    AuditLog,
    Document,
    FAQ,
    MessageLog,
    Payment,
    PaymentRequisite,
    PaymentStatus,
    PriorityLevel,
    ServiceAccess,
    User,
    UserRole,
)


async def get_user_by_telegram_id(session: AsyncSession, telegram_id: int) -> User | None:
    result = await session.execute(select(User).where(User.telegram_id == telegram_id))
    return result.scalar_one_or_none()


async def get_user_by_id(session: AsyncSession, user_id: int) -> User | None:
    result = await session.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def create_or_update_user(
    session: AsyncSession,
    telegram_id: int,
    *,
    full_name: str | None = None,
    phone: str | None = None,
    iin: str | None = None,
    city: str | None = None,
    role: str | None = None,
) -> User:
    user = await get_user_by_telegram_id(session, telegram_id)
    if user is None:
        user = User(
            telegram_id=telegram_id,
            role=role or UserRole.CLIENT.value,
            full_name=full_name,
            phone=phone,
            iin=iin,
            city=city,
        )
        session.add(user)
    else:
        if full_name is not None:
            user.full_name = full_name
        if phone is not None:
            user.phone = phone
        if iin is not None:
            user.iin = iin
        if city is not None:
            user.city = city
        if role is not None:
            user.role = role
    await session.commit()
    await session.refresh(user)
    return user


async def list_staff(session: AsyncSession, roles: Sequence[str] | None = None) -> list[User]:
    stmt = select(User).where(User.role != UserRole.CLIENT.value).order_by(User.id.asc())
    if roles:
        stmt = stmt.where(User.role.in_(list(roles)))
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def create_application(
    session: AsyncSession,
    *,
    user_id: int,
    category: str,
    description: str,
    extra_data: str | None,
    priority: str,
    subcategory: str | None = None,
) -> Application:
    application = Application(
        user_id=user_id,
        category=category,
        description=description,
        extra_data=extra_data,
        priority=priority or PriorityLevel.NORMAL.value,
        subcategory=subcategory,
        status=ApplicationStatus.NEW.value,
    )
    session.add(application)
    await session.flush()
    application.application_number = f"LC-{datetime.now(timezone.utc):%Y%m%d}-{application.id:05d}"
    await session.commit()
    return await get_application_by_id(session, application.id, with_related=True)  # type: ignore[arg-type]


async def get_application_by_id(
    session: AsyncSession,
    application_id: int,
    *,
    with_related: bool = False,
) -> Application | None:
    stmt: Select[tuple[Application]] = select(Application).where(Application.id == application_id)
    if with_related:
        stmt = stmt.options(
            selectinload(Application.user),
            selectinload(Application.assignee),
            selectinload(Application.documents),
            selectinload(Application.payments),
            selectinload(Application.message_logs),
        )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def get_application_by_number(
    session: AsyncSession,
    application_number: str,
) -> Application | None:
    stmt = (
        select(Application)
        .where(Application.application_number == application_number)
        .options(
            selectinload(Application.user),
            selectinload(Application.assignee),
            selectinload(Application.documents),
            selectinload(Application.payments),
        )
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def list_user_applications(session: AsyncSession, user_id: int) -> list[Application]:
    stmt = (
        select(Application)
        .where(Application.user_id == user_id)
        .options(
            selectinload(Application.assignee),
            selectinload(Application.documents),
            selectinload(Application.payments),
        )
        .order_by(Application.created_at.desc(), Application.id.desc())
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def list_applications(
    session: AsyncSession,
    *,
    statuses: Sequence[str] | None = None,
    limit: int = 20,
) -> list[Application]:
    stmt = (
        select(Application)
        .options(
            selectinload(Application.user),
            selectinload(Application.assignee),
            selectinload(Application.documents),
            selectinload(Application.payments),
        )
        .order_by(Application.created_at.desc(), Application.id.desc())
        .limit(limit)
    )
    if statuses:
        stmt = stmt.where(Application.status.in_(list(statuses)))
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def search_applications_for_staff(
    session: AsyncSession,
    *,
    staff_user_id: int | None = None,
    role: str | None = None,
    statuses: Sequence[str] | None = None,
    limit: int = 20,
) -> list[Application]:
    stmt = (
        select(Application)
        .options(
            selectinload(Application.user),
            selectinload(Application.assignee),
            selectinload(Application.documents),
            selectinload(Application.payments),
        )
        .order_by(Application.created_at.desc(), Application.id.desc())
        .limit(limit)
    )
    if statuses:
        stmt = stmt.where(Application.status.in_(list(statuses)))
    if staff_user_id and role in {UserRole.LAWYER.value, UserRole.OPERATOR.value, UserRole.ACCOUNTANT.value}:
        stmt = stmt.where(or_(Application.assigned_to == staff_user_id, Application.assigned_to.is_(None)))
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def assign_application(session: AsyncSession, application_id: int, assignee_id: int | None) -> Application | None:
    application = await get_application_by_id(session, application_id, with_related=True)
    if not application:
        return None
    application.assigned_to = assignee_id
    if application.status == ApplicationStatus.NEW.value:
        application.status = ApplicationStatus.ON_REVIEW.value
    await session.commit()
    return await get_application_by_id(session, application_id, with_related=True)


async def update_application_status(session: AsyncSession, application_id: int, status: str) -> Application | None:
    application = await get_application_by_id(session, application_id, with_related=True)
    if not application:
        return None
    application.status = status
    await session.commit()
    return await get_application_by_id(session, application_id, with_related=True)


async def add_document(
    session: AsyncSession,
    *,
    application_id: int,
    file_id: str,
    file_type: str,
    file_name: str | None,
    uploaded_by: int | None,
) -> Document:
    document = Document(
        application_id=application_id,
        file_id=file_id,
        file_type=file_type,
        file_name=file_name,
        uploaded_by=uploaded_by,
    )
    session.add(document)
    await session.commit()
    await session.refresh(document)
    return document


async def list_documents(session: AsyncSession, application_id: int) -> list[Document]:
    result = await session.execute(
        select(Document).where(Document.application_id == application_id).order_by(Document.id.asc())
    )
    return list(result.scalars().all())


async def get_or_create_payment(
    session: AsyncSession,
    *,
    application_id: int,
    amount: int,
) -> Payment:
    result = await session.execute(select(Payment).where(Payment.application_id == application_id))
    payment = result.scalar_one_or_none()
    if payment is None:
        payment = Payment(
            application_id=application_id,
            amount=amount,
            payment_status=PaymentStatus.AWAITING_RECEIPT.value,
        )
        session.add(payment)
    else:
        payment.amount = amount
        if payment.payment_status == PaymentStatus.NOT_REQUIRED.value:
            payment.payment_status = PaymentStatus.AWAITING_RECEIPT.value
    await session.commit()
    await session.refresh(payment)
    return payment


async def get_payment_by_application(session: AsyncSession, application_id: int) -> Payment | None:
    result = await session.execute(select(Payment).where(Payment.application_id == application_id))
    return result.scalar_one_or_none()


async def list_payments_by_status(
    session: AsyncSession,
    statuses: Sequence[str],
    limit: int = 20,
) -> list[Payment]:
    result = await session.execute(
        select(Payment)
        .options(selectinload(Payment.application).selectinload(Application.user))
        .where(Payment.payment_status.in_(list(statuses)))
        .order_by(Payment.created_at.desc(), Payment.id.desc())
        .limit(limit)
    )
    return list(result.scalars().all())


async def update_payment_receipt(
    session: AsyncSession,
    *,
    application_id: int,
    receipt_file_id: str,
) -> Payment | None:
    payment = await get_payment_by_application(session, application_id)
    if payment is None:
        requisites = await get_requisite_by_category_for_application(session, application_id)
        amount = requisites.amount if requisites else 0
        payment = await get_or_create_payment(session, application_id=application_id, amount=amount)
    payment.receipt_file_id = receipt_file_id
    payment.payment_status = PaymentStatus.UNDER_REVIEW.value
    payment.paid_at = datetime.now(timezone.utc)
    await session.commit()
    return await get_payment_by_application(session, application_id)


async def confirm_payment(
    session: AsyncSession,
    *,
    application_id: int,
    checked_by: int,
) -> Payment | None:
    payment = await get_payment_by_application(session, application_id)
    if not payment:
        return None
    payment.payment_status = PaymentStatus.CONFIRMED.value
    payment.checked_by = checked_by
    await session.commit()
    application = await get_application_by_id(session, application_id, with_related=False)
    if application:
        application.status = ApplicationStatus.IN_WORK.value
        await session.commit()
    return await get_payment_by_application(session, application_id)


async def reject_payment(
    session: AsyncSession,
    *,
    application_id: int,
    checked_by: int,
) -> Payment | None:
    payment = await get_payment_by_application(session, application_id)
    if not payment:
        return None
    payment.payment_status = PaymentStatus.REJECTED.value
    payment.checked_by = checked_by
    await session.commit()
    return await get_payment_by_application(session, application_id)


async def add_message_log(
    session: AsyncSession,
    *,
    application_id: int,
    sender_role: str,
    sender_id: int,
    message_text: str,
    is_internal: bool = False,
) -> MessageLog:
    message_log = MessageLog(
        application_id=application_id,
        sender_role=sender_role,
        sender_id=sender_id,
        message_text=message_text,
        is_internal=is_internal,
    )
    session.add(message_log)
    await session.commit()
    await session.refresh(message_log)
    return message_log


async def open_service_access(
    session: AsyncSession,
    *,
    user_id: int,
    access_type: str,
    opened_by: int | None,
) -> ServiceAccess:
    access = ServiceAccess(
        user_id=user_id,
        access_type=access_type,
        access_status=AccessStatus.OPEN.value,
        opened_by=opened_by,
    )
    session.add(access)
    await session.commit()
    await session.refresh(access)
    return access


async def close_service_access(
    session: AsyncSession,
    *,
    user_id: int,
    access_type: str,
    closed_by: int | None,
) -> ServiceAccess | None:
    result = await session.execute(
        select(ServiceAccess)
        .where(
            ServiceAccess.user_id == user_id,
            ServiceAccess.access_type == access_type,
            ServiceAccess.access_status == AccessStatus.OPEN.value,
        )
        .order_by(ServiceAccess.id.desc())
    )
    access = result.scalars().first()
    if not access:
        return None
    access.access_status = AccessStatus.CLOSED.value
    access.closed_by = closed_by
    await session.commit()
    return access


async def list_faq(session: AsyncSession) -> list[FAQ]:
    result = await session.execute(select(FAQ).where(FAQ.is_active.is_(True)).order_by(FAQ.id.asc()))
    return list(result.scalars().all())


async def add_faq(session: AsyncSession, *, question: str, answer: str) -> FAQ:
    faq = FAQ(question=question, answer=answer, is_active=True)
    session.add(faq)
    await session.commit()
    await session.refresh(faq)
    return faq


async def get_faq_by_id(session: AsyncSession, faq_id: int) -> FAQ | None:
    result = await session.execute(select(FAQ).where(FAQ.id == faq_id))
    return result.scalar_one_or_none()


async def add_audit_log(
    session: AsyncSession,
    *,
    actor_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int | None = None,
    details: str | None = None,
) -> AuditLog:
    log = AuditLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
    )
    session.add(log)
    await session.commit()
    await session.refresh(log)
    return log


async def list_audit_logs(session: AsyncSession, limit: int = 20) -> list[AuditLog]:
    result = await session.execute(
        select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit)
    )
    return list(result.scalars().all())


async def get_requisite_by_category(session: AsyncSession, category: str) -> PaymentRequisite | None:
    result = await session.execute(
        select(PaymentRequisite).where(
            PaymentRequisite.category == category,
            PaymentRequisite.is_active.is_(True),
        )
    )
    return result.scalar_one_or_none()


async def get_requisite_by_category_for_application(
    session: AsyncSession,
    application_id: int,
) -> PaymentRequisite | None:
    application = await get_application_by_id(session, application_id, with_related=False)
    if not application:
        return None
    return await get_requisite_by_category(session, application.category)


async def upsert_requisite(
    session: AsyncSession,
    *,
    category: str,
    service_name: str,
    amount: int,
    recipient_name: str,
    bank_name: str,
    iban: str,
    account_number: str | None,
    bik: str | None,
    payment_purpose: str,
    instruction: str,
) -> PaymentRequisite:
    requisite = await get_requisite_by_category(session, category)
    if requisite is None:
        requisite = PaymentRequisite(
            category=category,
            service_name=service_name,
            amount=amount,
            recipient_name=recipient_name,
            bank_name=bank_name,
            iban=iban,
            account_number=account_number,
            bik=bik,
            payment_purpose=payment_purpose,
            instruction=instruction,
            is_active=True,
        )
        session.add(requisite)
    else:
        requisite.service_name = service_name
        requisite.amount = amount
        requisite.recipient_name = recipient_name
        requisite.bank_name = bank_name
        requisite.iban = iban
        requisite.account_number = account_number
        requisite.bik = bik
        requisite.payment_purpose = payment_purpose
        requisite.instruction = instruction
        requisite.is_active = True
    await session.commit()
    await session.refresh(requisite)
    return requisite


async def seed_defaults(session: AsyncSession, settings: Settings) -> None:
    faq_count = await session.scalar(select(func.count(FAQ.id)))
    if not faq_count:
        for item in DEFAULT_FAQ:
            session.add(FAQ(question=item["question"], answer=item["answer"], is_active=True))

    for category, payload in DEFAULT_REQUISITES.items():
        existing = await get_requisite_by_category(session, category)
        if existing:
            continue
        session.add(
            PaymentRequisite(
                category=category,
                service_name=str(payload["service_name"]),
                amount=int(payload["amount"]),
                recipient_name=settings.payment_recipient,
                bank_name=settings.payment_bank,
                iban=settings.payment_iban,
                account_number=settings.payment_account,
                bik=settings.payment_bik,
                payment_purpose=f"Оплата за услугу: {CATEGORY_TITLES.get(category, category)}",
                instruction="После оплаты обязательно направьте чек в этот бот через кнопку «Отправить чек».",
                is_active=True,
            )
        )

    await session.commit()
