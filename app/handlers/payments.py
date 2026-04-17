from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.database import crud
from app.database.models import ApplicationStatus, User, UserRole
from app.keyboards.client_kb import finish_upload_keyboard
from app.keyboards.inline_kb import applications_keyboard
from app.services.notification_service import notify_client, notify_roles
from app.services.payment_service import format_requisites_text
from app.states.application_states import DocumentUploadStates, ReceiptUploadStates

router = Router()


def extract_telegram_file(message: Message) -> tuple[str | None, str | None, str | None]:
    if message.document:
        return message.document.file_id, "document", message.document.file_name
    if message.photo:
        return message.photo[-1].file_id, "photo", "photo.jpg"
    return None, None, None


@router.message(F.text == "Загрузить документы")
async def select_application_for_documents(
    message: Message,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
    state: FSMContext,
) -> None:
    if current_user is None:
        await message.answer("Сначала пройдите регистрацию через /start.")
        return

    async with session_factory() as session:
        applications = await crud.list_user_applications(session, current_user.id)

    if not applications:
        await message.answer("У вас нет обращений, к которым можно прикрепить документы.")
        return

    await state.set_state(DocumentUploadStates.waiting_application)
    await message.answer(
        "Выберите обращение, к которому нужно прикрепить документы.",
        reply_markup=applications_keyboard(applications, "doc_app"),
    )


@router.callback_query(F.data.startswith("client_upload_doc:"))
@router.callback_query(F.data.startswith("doc_app:"))
async def start_document_upload(callback: CallbackQuery, state: FSMContext) -> None:
    application_id = int(callback.data.split(":")[1])
    await state.update_data(application_id=application_id)
    await state.set_state(DocumentUploadStates.waiting_file)
    await callback.message.answer(
        "Отправляйте документы по одному сообщению: фото, PDF, скриншоты или файлы. "
        "Когда закончите, нажмите «Готово».",
        reply_markup=finish_upload_keyboard(),
    )
    await callback.answer()


@router.message(DocumentUploadStates.waiting_file, F.text == "Готово")
async def finish_document_upload(message: Message, state: FSMContext, current_user: User | None) -> None:
    await state.clear()
    await message.answer("Загрузка документов завершена.")
    if current_user and current_user.role == UserRole.CLIENT.value:
        await message.answer("Документы переданы в работу.")


@router.message(DocumentUploadStates.waiting_file)
async def receive_document_upload(
    message: Message,
    state: FSMContext,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
    settings,
    bot,
) -> None:
    file_id, file_type, file_name = extract_telegram_file(message)
    if not file_id or not file_type:
        await message.answer("Поддерживаются фото и документы. Отправьте файл или нажмите «Готово».")
        return

    data = await state.get_data()
    application_id = int(data["application_id"])

    async with session_factory() as session:
        application = await crud.get_application_by_id(session, application_id, with_related=True)
        if not application:
            await message.answer("Обращение не найдено.")
            await state.clear()
            return

        await crud.add_document(
            session,
            application_id=application_id,
            file_id=file_id,
            file_type=file_type,
            file_name=file_name,
            uploaded_by=current_user.id if current_user else None,
        )
        if application.status == ApplicationStatus.NEW.value:
            application.status = ApplicationStatus.ON_REVIEW.value
            await session.commit()
        await crud.add_audit_log(
            session,
            actor_id=current_user.id if current_user else None,
            action="upload_document",
            entity_type="application",
            entity_id=application_id,
            details=file_name or file_type,
        )

    await message.answer("Документ сохранен. Можете отправить следующий файл или нажать «Готово».")
    await notify_roles(
        bot,
        session_factory,
        text=f"<b>Новый документ</b>\nОбращение: {application.application_number}\nКлиент: {application.user.full_name or 'Не указан'}",
        roles=[UserRole.OPERATOR.value, UserRole.LAWYER.value, UserRole.ADMIN.value, UserRole.SUPERADMIN.value],
        extra_ids=settings.admin_ids,
    )


@router.message(F.text == "Получить реквизиты")
async def select_application_for_requisites(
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
        await message.answer("Сначала создайте обращение.")
        return

    await message.answer(
        "Выберите обращение, по которому нужны реквизиты.",
        reply_markup=applications_keyboard(applications, "client_req"),
    )


@router.callback_query(F.data.startswith("client_req:"))
async def send_requisites_to_client(
    callback: CallbackQuery,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    application_id = int(callback.data.split(":")[1])
    async with session_factory() as session:
        application = await crud.get_application_by_id(session, application_id, with_related=True)
        if not application:
            await callback.answer("Обращение не найдено.", show_alert=True)
            return

        requisite = await crud.get_requisite_by_category(session, application.category)
        if not requisite:
            await callback.message.answer("Реквизиты пока не настроены. Пожалуйста, свяжитесь с сотрудником.")
            await callback.answer()
            return

        await crud.get_or_create_payment(session, application_id=application.id, amount=requisite.amount)
        if application.status in {ApplicationStatus.NEW.value, ApplicationStatus.ON_REVIEW.value, ApplicationStatus.WAITING_DOCUMENTS.value}:
            application.status = ApplicationStatus.WAITING_PAYMENT.value
            await session.commit()

        text = format_requisites_text(application, requisite)

    await callback.message.answer(text)
    await callback.answer()


@router.message(F.text == "Отправить чек")
async def select_application_for_receipt(
    message: Message,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
    state: FSMContext,
) -> None:
    if current_user is None:
        await message.answer("Сначала пройдите регистрацию через /start.")
        return

    async with session_factory() as session:
        applications = await crud.list_user_applications(session, current_user.id)

    if not applications:
        await message.answer("Сначала создайте обращение.")
        return

    await state.set_state(ReceiptUploadStates.waiting_application)
    await message.answer(
        "Выберите обращение, по которому хотите отправить чек.",
        reply_markup=applications_keyboard(applications, "client_receipt"),
    )


@router.callback_query(F.data.startswith("client_receipt:"))
async def start_receipt_upload(callback: CallbackQuery, state: FSMContext) -> None:
    application_id = int(callback.data.split(":")[1])
    await state.update_data(application_id=application_id)
    await state.set_state(ReceiptUploadStates.waiting_file)
    await callback.message.answer("Отправьте фото или PDF с чеком об оплате.")
    await callback.answer()


@router.message(ReceiptUploadStates.waiting_file)
async def receive_receipt_upload(
    message: Message,
    state: FSMContext,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
    settings,
    bot,
) -> None:
    file_id, file_type, file_name = extract_telegram_file(message)
    if not file_id:
        await message.answer("Поддерживаются фото и документы. Отправьте чек еще раз.")
        return

    data = await state.get_data()
    application_id = int(data["application_id"])

    async with session_factory() as session:
        application = await crud.get_application_by_id(session, application_id, with_related=True)
        if not application:
            await message.answer("Обращение не найдено.")
            await state.clear()
            return

        await crud.update_payment_receipt(session, application_id=application_id, receipt_file_id=file_id)
        application.status = ApplicationStatus.PAYMENT_CHECK.value
        await session.commit()
        await crud.add_audit_log(
            session,
            actor_id=current_user.id if current_user else None,
            action="upload_receipt",
            entity_type="payment",
            entity_id=application_id,
            details=file_name or file_type or "receipt",
        )

    await state.clear()
    await message.answer(
        "Чек получен и передан на проверку. После подтверждения оплаты мы уведомим вас."
    )

    notify_text = (
        "<b>Новый чек на проверку</b>\n"
        f"Обращение: {application.application_number}\n"
        f"Клиент: {application.user.full_name or 'Не указан'}"
    )
    await notify_roles(
        bot,
        session_factory,
        text=notify_text,
        roles=[UserRole.ACCOUNTANT.value, UserRole.ADMIN.value, UserRole.SUPERADMIN.value],
        extra_ids=settings.admin_ids,
    )
