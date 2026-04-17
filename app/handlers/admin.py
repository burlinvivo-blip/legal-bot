from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import APPLICATION_STATUS_TITLES, CATEGORY_TITLES
from app.database import crud
from app.database.models import ApplicationStatus, PaymentStatus, User, UserRole
from app.filters.role_filter import RoleFilter
from app.keyboards.admin_kb import admin_main_menu
from app.keyboards.inline_kb import (
    admin_application_actions_keyboard,
    applications_keyboard,
    assign_staff_keyboard,
    requisites_categories_keyboard,
    staff_roles_keyboard,
    status_filter_keyboard,
    statuses_keyboard,
)
from app.services import access_service
from app.services.application_service import format_application_card
from app.services.notification_service import notify_client
from app.services.payment_service import format_payment_card, format_requisites_text
from app.states.application_states import AdminStates

router = Router()
router.message.filter(
    RoleFilter(
        UserRole.ADMIN.value,
        UserRole.SUPERADMIN.value,
        UserRole.LAWYER.value,
        UserRole.OPERATOR.value,
        UserRole.ACCOUNTANT.value,
    )
)
router.callback_query.filter(
    RoleFilter(
        UserRole.ADMIN.value,
        UserRole.SUPERADMIN.value,
        UserRole.LAWYER.value,
        UserRole.OPERATOR.value,
        UserRole.ACCOUNTANT.value,
    )
)


def can_manage_staff(user: User | None) -> bool:
    return user is not None and user.role in {UserRole.ADMIN.value, UserRole.SUPERADMIN.value}


async def list_and_send_applications(
    message: Message,
    session_factory: async_sessionmaker[AsyncSession],
    *,
    statuses: list[str] | None = None,
    current_user: User | None = None,
    title: str = "Список обращений",
) -> None:
    async with session_factory() as session:
        applications = await crud.search_applications_for_staff(
            session,
            staff_user_id=current_user.id if current_user else None,
            role=current_user.role if current_user else None,
            statuses=statuses,
            limit=20,
        )
    if not applications:
        await message.answer("Подходящих обращений не найдено.")
        return
    await message.answer(title, reply_markup=applications_keyboard(applications, "admin_app"))


@router.message(F.text == "Новые заявки")
async def new_applications_handler(
    message: Message,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await list_and_send_applications(
        message,
        session_factory,
        statuses=[
            ApplicationStatus.NEW.value,
            ApplicationStatus.ON_REVIEW.value,
            ApplicationStatus.WAITING_DOCUMENTS.value,
            ApplicationStatus.WAITING_PAYMENT.value,
            ApplicationStatus.PAYMENT_CHECK.value,
        ],
        current_user=current_user,
        title="Актуальные заявки:",
    )


@router.message(F.text == "Все заявки")
async def all_applications_handler(
    message: Message,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await list_and_send_applications(
        message,
        session_factory,
        statuses=None,
        current_user=current_user,
        title="Последние заявки:",
    )


@router.message(F.text == "Заявки по статусу")
async def filter_by_status_handler(message: Message) -> None:
    await message.answer("Выберите статус для фильтрации.", reply_markup=status_filter_keyboard())


@router.callback_query(F.data.startswith("admin_filter_status:"))
async def filter_by_status_callback(
    callback: CallbackQuery,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    status = callback.data.split(":")[1]
    async with session_factory() as session:
        applications = await crud.search_applications_for_staff(
            session,
            staff_user_id=current_user.id if current_user else None,
            role=current_user.role if current_user else None,
            statuses=[status],
            limit=20,
        )
    if not applications:
        await callback.message.answer("Заявок с таким статусом не найдено.")
        await callback.answer()
        return
    await callback.message.answer(
        f"Заявки со статусом «{APPLICATION_STATUS_TITLES.get(status, status)}»:",
        reply_markup=applications_keyboard(applications, "admin_app"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_app:"))
async def admin_application_card(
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
        reply_markup=admin_application_actions_keyboard(application.id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_assign:"))
async def choose_assignee(
    callback: CallbackQuery,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    application_id = int(callback.data.split(":")[1])
    async with session_factory() as session:
        staff = await crud.list_staff(
            session,
            roles=[
                UserRole.LAWYER.value,
                UserRole.OPERATOR.value,
                UserRole.ACCOUNTANT.value,
                UserRole.ADMIN.value,
                UserRole.SUPERADMIN.value,
            ],
        )
    if not staff:
        await callback.message.answer("Сотрудники не найдены.")
        await callback.answer()
        return
    await callback.message.answer(
        "Выберите ответственного сотрудника:",
        reply_markup=assign_staff_keyboard(application_id, staff),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_assign_to:"))
async def assign_to_user(
    callback: CallbackQuery,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
    bot,
) -> None:
    _, application_id_raw, assignee_id_raw = callback.data.split(":")
    application_id = int(application_id_raw)
    assignee_id = int(assignee_id_raw)

    async with session_factory() as session:
        application = await crud.assign_application(session, application_id, assignee_id if assignee_id else None)
        if not application:
            await callback.answer("Обращение не найдено.", show_alert=True)
            return
        await crud.add_audit_log(
            session,
            actor_id=current_user.id if current_user else None,
            action="assign_application",
            entity_type="application",
            entity_id=application.id,
            details=f"assigned_to={assignee_id}",
        )
        assignee = await crud.get_user_by_id(session, assignee_id) if assignee_id else None

    if assignee:
        await notify_client(
            bot,
            assignee.telegram_id,
            f"Вам назначено обращение {application.application_number}.",
        )

    await callback.message.answer("Ответственный обновлен.")
    await callback.answer()


@router.callback_query(F.data.startswith("admin_status:"))
async def change_status_menu(callback: CallbackQuery, state: FSMContext) -> None:
    application_id = int(callback.data.split(":")[1])
    await state.update_data(admin_status_application_id=application_id)
    await callback.message.answer("Выберите новый статус:", reply_markup=statuses_keyboard())
    await callback.answer()


@router.callback_query(F.data.startswith("admin_set_status:"))
async def set_status_callback(
    callback: CallbackQuery,
    state: FSMContext,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
    bot,
) -> None:
    status = callback.data.split(":")[1]
    data = await state.get_data()
    application_id = int(data.get("admin_status_application_id", 0))
    if not application_id:
        await callback.answer("Не удалось определить обращение.", show_alert=True)
        return

    async with session_factory() as session:
        application = await crud.update_application_status(session, application_id, status)
        if not application:
            await callback.answer("Обращение не найдено.", show_alert=True)
            return
        await crud.add_audit_log(
            session,
            actor_id=current_user.id if current_user else None,
            action="change_status",
            entity_type="application",
            entity_id=application.id,
            details=status,
        )
        client = application.user

    await notify_client(
        bot,
        client.telegram_id,
        f"Статус вашего обращения {application.application_number} изменен: <b>{APPLICATION_STATUS_TITLES.get(status, status)}</b>.",
    )
    await state.update_data(admin_status_application_id=None)
    await callback.message.answer("Статус обновлен.")
    await callback.answer()


@router.callback_query(F.data.startswith("admin_docs:"))
async def show_documents_to_staff(
    callback: CallbackQuery,
    session_factory: async_sessionmaker[AsyncSession],
    bot,
) -> None:
    application_id = int(callback.data.split(":")[1])
    async with session_factory() as session:
        application = await crud.get_application_by_id(session, application_id, with_related=True)
        documents = await crud.list_documents(session, application_id)

    if not application:
        await callback.answer("Обращение не найдено.", show_alert=True)
        return

    if not documents:
        await callback.message.answer("Документы по этому обращению отсутствуют.")
        await callback.answer()
        return

    await callback.message.answer(f"Документы по обращению {application.application_number}:")
    for document in documents:
        if document.file_type == "photo":
            await bot.send_photo(callback.from_user.id, document.file_id, caption=document.file_name or "Фото")
        else:
            await bot.send_document(callback.from_user.id, document.file_id, caption=document.file_name or "Документ")
    await callback.answer()


@router.callback_query(F.data.startswith("admin_send_req:"))
async def send_requisites_by_staff(
    callback: CallbackQuery,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
    bot,
) -> None:
    application_id = int(callback.data.split(":")[1])
    async with session_factory() as session:
        application = await crud.get_application_by_id(session, application_id, with_related=True)
        if not application:
            await callback.answer("Обращение не найдено.", show_alert=True)
            return
        requisite = await crud.get_requisite_by_category(session, application.category)
        if not requisite:
            await callback.message.answer("Реквизиты не настроены.")
            await callback.answer()
            return
        await crud.get_or_create_payment(session, application_id=application.id, amount=requisite.amount)
        if application.status not in {ApplicationStatus.PAYMENT_CHECK.value, ApplicationStatus.IN_WORK.value, ApplicationStatus.COMPLETED.value}:
            application.status = ApplicationStatus.WAITING_PAYMENT.value
            await session.commit()
        await crud.add_audit_log(
            session,
            actor_id=current_user.id if current_user else None,
            action="send_requisites",
            entity_type="application",
            entity_id=application.id,
            details=requisite.service_name,
        )

    text = format_requisites_text(application, requisite)
    await notify_client(bot, application.user.telegram_id, text)
    await callback.message.answer("Реквизиты отправлены клиенту.")
    await callback.answer()


@router.message(F.text == "Платежи")
async def payments_queue_handler(message: Message, session_factory: async_sessionmaker[AsyncSession]) -> None:
    async with session_factory() as session:
        payments = await crud.list_payments_by_status(
            session,
            statuses=[PaymentStatus.UNDER_REVIEW.value, PaymentStatus.AWAITING_RECEIPT.value],
            limit=20,
        )

    if not payments:
        await message.answer("Платежей на проверке нет.")
        return

    for payment in payments:
        await message.answer(format_payment_card(payment))


@router.callback_query(F.data.startswith("admin_confirm_pay:"))
async def confirm_payment_callback(
    callback: CallbackQuery,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
    bot,
) -> None:
    application_id = int(callback.data.split(":")[1])

    async with session_factory() as session:
        payment = await crud.confirm_payment(
            session,
            application_id=application_id,
            checked_by=current_user.id if current_user else 0,
        )
        application = await crud.get_application_by_id(session, application_id, with_related=True)
        if not payment or not application:
            await callback.answer("Платеж не найден.", show_alert=True)
            return
        await crud.add_audit_log(
            session,
            actor_id=current_user.id if current_user else None,
            action="confirm_payment",
            entity_type="payment",
            entity_id=payment.id,
            details=f"application={application.application_number}",
        )

    if payment.receipt_file_id:
        try:
            await bot.send_document(callback.from_user.id, payment.receipt_file_id, caption="Подтвержденный чек")
        except Exception:
            pass

    await notify_client(
        bot,
        application.user.telegram_id,
        f"Оплата по обращению {application.application_number} подтверждена. Дело переведено в работу.",
    )
    await callback.message.answer("Оплата подтверждена.")
    await callback.answer()


@router.callback_query(F.data.startswith("admin_msg:"))
async def start_admin_message(callback: CallbackQuery, state: FSMContext) -> None:
    application_id = int(callback.data.split(":")[1])
    await state.update_data(message_application_id=application_id)
    await state.set_state(AdminStates.waiting_message_to_client)
    await callback.message.answer("Введите сообщение, которое нужно отправить клиенту.")
    await callback.answer()


@router.message(AdminStates.waiting_message_to_client)
async def send_message_to_client(
    message: Message,
    state: FSMContext,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
    bot,
) -> None:
    text = (message.text or "").strip()
    if not text:
        await message.answer("Сообщение должно быть текстовым.")
        return

    data = await state.get_data()
    application_id = int(data["message_application_id"])
    async with session_factory() as session:
        application = await crud.get_application_by_id(session, application_id, with_related=True)
        if not application:
            await message.answer("Обращение не найдено.")
            await state.clear()
            return
        await crud.add_message_log(
            session,
            application_id=application.id,
            sender_role=current_user.role if current_user else "staff",
            sender_id=message.from_user.id,
            message_text=text,
            is_internal=False,
        )
        await crud.add_audit_log(
            session,
            actor_id=current_user.id if current_user else None,
            action="send_client_message",
            entity_type="application",
            entity_id=application.id,
            details=text[:250],
        )

    await notify_client(
        bot,
        application.user.telegram_id,
        f"<b>Сообщение от сотрудника по обращению {application.application_number}</b>\n{text}",
    )
    await state.clear()
    await message.answer("Сообщение отправлено клиенту.")


@router.callback_query(F.data.startswith("admin_comment:"))
async def start_internal_comment(callback: CallbackQuery, state: FSMContext) -> None:
    application_id = int(callback.data.split(":")[1])
    await state.update_data(comment_application_id=application_id)
    await state.set_state(AdminStates.waiting_internal_comment)
    await callback.message.answer("Введите внутренний комментарий. Он сохранится только для сотрудников.")
    await callback.answer()


@router.message(AdminStates.waiting_internal_comment)
async def save_internal_comment(
    message: Message,
    state: FSMContext,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    text = (message.text or "").strip()
    if not text:
        await message.answer("Комментарий должен быть текстовым.")
        return

    data = await state.get_data()
    application_id = int(data["comment_application_id"])
    async with session_factory() as session:
        application = await crud.get_application_by_id(session, application_id, with_related=True)
        if not application:
            await message.answer("Обращение не найдено.")
            await state.clear()
            return
        await crud.add_message_log(
            session,
            application_id=application.id,
            sender_role=current_user.role if current_user else "staff",
            sender_id=message.from_user.id,
            message_text=text,
            is_internal=True,
        )
        await crud.add_audit_log(
            session,
            actor_id=current_user.id if current_user else None,
            action="add_internal_comment",
            entity_type="application",
            entity_id=application.id,
            details=text[:250],
        )

    await state.clear()
    await message.answer("Внутренний комментарий сохранен.")


@router.callback_query(F.data.startswith("admin_open_access:"))
@router.callback_query(F.data.startswith("admin_close_access:"))
async def access_action_start(callback: CallbackQuery, state: FSMContext) -> None:
    raw_action, application_id_raw = callback.data.split(":")
    action = raw_action
    application_id = int(application_id_raw)
    await state.update_data(access_application_id=application_id, access_action=action)
    await state.set_state(AdminStates.waiting_access_type)
    prompt = "Укажите название доступа или банковского сервиса, который нужно открыть / закрыть."
    await callback.message.answer(prompt)
    await callback.answer()


@router.message(AdminStates.waiting_access_type)
async def access_action_finish(
    message: Message,
    state: FSMContext,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
    bot,
) -> None:
    access_type = (message.text or "").strip()
    if not access_type:
        await message.answer("Укажите тип доступа текстом.")
        return

    data = await state.get_data()
    application_id = int(data["access_application_id"])
    action = data["access_action"]

    async with session_factory() as session:
        application = await crud.get_application_by_id(session, application_id, with_related=True)
        if not application:
            await message.answer("Обращение не найдено.")
            await state.clear()
            return

        if action == "open_access":
            await access_service.open_access(
                session,
                user_id=application.user_id,
                access_type=access_type,
                opened_by=current_user.id if current_user else None,
            )
            action_text = "открыт"
        else:
            await access_service.close_access(
                session,
                user_id=application.user_id,
                access_type=access_type,
                closed_by=current_user.id if current_user else None,
            )
            action_text = "закрыт"

        await crud.add_audit_log(
            session,
            actor_id=current_user.id if current_user else None,
            action=action,
            entity_type="service_access",
            entity_id=application.user_id,
            details=access_type,
        )

    await notify_client(
        bot,
        application.user.telegram_id,
        f"По вашему обращению {application.application_number} доступ «{access_type}» {action_text}.",
    )
    await state.clear()
    await message.answer(f"Доступ «{access_type}» успешно обработан.")


@router.message(F.text == "Управление сотрудниками")
async def employee_management_start(message: Message, current_user: User | None, state: FSMContext) -> None:
    if not can_manage_staff(current_user):
        await message.answer("У вас нет прав для управления сотрудниками.")
        return
    await state.set_state(AdminStates.waiting_employee_telegram_id)
    await message.answer(
        "Отправьте Telegram ID сотрудника.\n"
        "Если сотрудник уже есть в базе, его роль будет обновлена."
    )


@router.message(AdminStates.waiting_employee_telegram_id)
async def employee_telegram_id_received(message: Message, current_user: User | None, state: FSMContext) -> None:
    if not can_manage_staff(current_user):
        await message.answer("Недостаточно прав.")
        await state.clear()
        return

    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer("Telegram ID должен состоять только из цифр.")
        return
    await state.update_data(new_employee_telegram_id=int(raw))
    await state.set_state(AdminStates.waiting_employee_full_name)
    await message.answer("Укажите ФИО сотрудника.")


@router.message(AdminStates.waiting_employee_full_name)
async def employee_name_received(message: Message, current_user: User | None, state: FSMContext) -> None:
    if not can_manage_staff(current_user):
        await message.answer("Недостаточно прав.")
        await state.clear()
        return
    full_name = (message.text or "").strip()
    if not full_name:
        await message.answer("ФИО не должно быть пустым.")
        return
    await state.update_data(new_employee_full_name=full_name)
    await message.answer("Выберите роль сотрудника.", reply_markup=staff_roles_keyboard("admin_set_emp_role"))


@router.callback_query(F.data.startswith("admin_set_emp_role:"))
async def set_employee_role(
    callback: CallbackQuery,
    current_user: User | None,
    state: FSMContext,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if not can_manage_staff(current_user):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return
    role = callback.data.split(":")[1]
    data = await state.get_data()
    telegram_id = int(data["new_employee_telegram_id"])
    full_name = data["new_employee_full_name"]

    async with session_factory() as session:
        user = await crud.create_or_update_user(
            session,
            telegram_id=telegram_id,
            full_name=full_name,
            role=role,
        )
        await crud.add_audit_log(
            session,
            actor_id=current_user.id if current_user else None,
            action="set_employee_role",
            entity_type="user",
            entity_id=user.id,
            details=role,
        )

    await state.clear()
    await callback.message.answer(f"Сотрудник {full_name} сохранен с ролью {role}.")
    await callback.answer()


@router.message(F.text == "Реквизиты")
async def requisites_menu(message: Message, current_user: User | None) -> None:
    if not can_manage_staff(current_user):
        await message.answer("У вас нет прав для изменения реквизитов.")
        return
    await message.answer(
        "Выберите категорию услуги, для которой нужно обновить реквизиты.",
        reply_markup=requisites_categories_keyboard(),
    )


@router.callback_query(F.data.startswith("admin_req_cat:"))
async def requisites_category_selected(callback: CallbackQuery, state: FSMContext, current_user: User | None) -> None:
    if not can_manage_staff(current_user):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return
    category = callback.data.split(":")[1]
    await state.update_data(requisite_category=category)
    await state.set_state(AdminStates.waiting_requisite_data)
    await callback.message.answer(
        "Отправьте новые реквизиты одной строкой в формате:\n\n"
        "<code>Название услуги|Сумма|Получатель|Банк|IBAN|Счет/телефон|БИК|Назначение платежа|Инструкция</code>"
    )
    await callback.answer()


@router.message(AdminStates.waiting_requisite_data)
async def save_requisites(
    message: Message,
    state: FSMContext,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if not can_manage_staff(current_user):
        await message.answer("Недостаточно прав.")
        await state.clear()
        return

    parts = [part.strip() for part in (message.text or "").split("|")]
    if len(parts) != 9:
        await message.answer("Неверный формат. Нужно 9 полей, разделенных символом |")
        return

    service_name, amount_raw, recipient_name, bank_name, iban, account_number, bik, purpose, instruction = parts
    if not amount_raw.isdigit():
        await message.answer("Сумма должна быть числом.")
        return

    data = await state.get_data()
    category = data["requisite_category"]

    async with session_factory() as session:
        requisite = await crud.upsert_requisite(
            session,
            category=category,
            service_name=service_name,
            amount=int(amount_raw),
            recipient_name=recipient_name,
            bank_name=bank_name,
            iban=iban,
            account_number=account_number,
            bik=bik,
            payment_purpose=purpose,
            instruction=instruction,
        )
        await crud.add_audit_log(
            session,
            actor_id=current_user.id if current_user else None,
            action="update_requisites",
            entity_type="payment_requisite",
            entity_id=requisite.id,
            details=category,
        )

    await state.clear()
    await message.answer(f"Реквизиты для категории «{CATEGORY_TITLES.get(category, category)}» обновлены.")


@router.message(F.text == "Добавить FAQ")
async def faq_add_start(message: Message, current_user: User | None, state: FSMContext) -> None:
    if not can_manage_staff(current_user):
        await message.answer("У вас нет прав для изменения FAQ.")
        return
    await state.set_state(AdminStates.waiting_faq_question)
    await message.answer("Отправьте вопрос для FAQ.")


@router.message(AdminStates.waiting_faq_question)
async def faq_question_received(message: Message, current_user: User | None, state: FSMContext) -> None:
    if not can_manage_staff(current_user):
        await message.answer("Недостаточно прав.")
        await state.clear()
        return
    question = (message.text or "").strip()
    if not question:
        await message.answer("Вопрос не должен быть пустым.")
        return
    await state.update_data(faq_question=question)
    await state.set_state(AdminStates.waiting_faq_answer)
    await message.answer("Теперь отправьте ответ для FAQ.")


@router.message(AdminStates.waiting_faq_answer)
async def faq_answer_received(
    message: Message,
    current_user: User | None,
    state: FSMContext,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if not can_manage_staff(current_user):
        await message.answer("Недостаточно прав.")
        await state.clear()
        return
    answer = (message.text or "").strip()
    if not answer:
        await message.answer("Ответ не должен быть пустым.")
        return

    data = await state.get_data()
    question = data["faq_question"]

    async with session_factory() as session:
        faq = await crud.add_faq(session, question=question, answer=answer)
        await crud.add_audit_log(
            session,
            actor_id=current_user.id if current_user else None,
            action="add_faq",
            entity_type="faq",
            entity_id=faq.id,
            details=question,
        )

    await state.clear()
    await message.answer("FAQ успешно добавлен.")


@router.message(F.text == "Логи")
async def audit_logs_handler(message: Message, current_user: User | None, session_factory: async_sessionmaker[AsyncSession]) -> None:
    if not can_manage_staff(current_user):
        await message.answer("У вас нет прав для просмотра логов.")
        return

    async with session_factory() as session:
        logs = await crud.list_audit_logs(session, limit=20)

    if not logs:
        await message.answer("Логи пока отсутствуют.")
        return

    lines = ["<b>Последние действия</b>"]
    for item in logs:
        created = item.created_at.strftime("%d.%m.%Y %H:%M") if item.created_at else "—"
        lines.append(
            f"{created} · {item.action} · {item.entity_type}#{item.entity_id or 0} · {item.details or ''}"
        )
    await message.answer("\n".join(lines))
