from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import CATEGORY_QUESTIONNAIRES, CATEGORY_TITLES, PRIORITY_TITLES
from app.database import crud
from app.database.models import ApplicationStatus, User, UserRole
from app.keyboards.inline_kb import categories_keyboard, priority_keyboard, yes_no_keyboard
from app.services.application_service import format_application_card
from app.services.notification_service import notify_roles
from app.states.application_states import ApplicationStates

router = Router()


@router.message(F.text == "Подать заявку")
async def create_application_start(message: Message, current_user: User | None, state: FSMContext) -> None:
    if current_user is None or not current_user.full_name or not current_user.phone or not current_user.city:
        await message.answer("Перед подачей обращения завершите регистрацию через /start.")
        return

    await state.clear()
    await state.set_state(ApplicationStates.waiting_category)
    await message.answer(
        "Выберите категорию обращения.",
        reply_markup=categories_keyboard(),
    )


@router.callback_query(F.data.startswith("cat:"))
async def category_selected(callback: CallbackQuery, state: FSMContext) -> None:
    category = callback.data.split(":")[1]
    questions = CATEGORY_QUESTIONNAIRES.get(category, [])
    await state.update_data(
        category=category,
        followup_questions=questions,
        followup_answers=[],
        followup_index=0,
    )
    if questions:
        await state.set_state(ApplicationStates.waiting_followup_answer)
        await callback.message.answer(
            f"<b>{CATEGORY_TITLES.get(category, category)}</b>\n\n{questions[0]}"
        )
    else:
        await state.set_state(ApplicationStates.waiting_description)
        await callback.message.answer("Кратко опишите вашу ситуацию.")
    await callback.answer()


@router.message(ApplicationStates.waiting_followup_answer)
async def handle_followup_answers(message: Message, state: FSMContext) -> None:
    answer = (message.text or "").strip()
    if not answer:
        await message.answer("Пожалуйста, отправьте ответ текстом.")
        return

    data = await state.get_data()
    questions: list[str] = data.get("followup_questions", [])
    answers: list[dict[str, str]] = data.get("followup_answers", [])
    index: int = data.get("followup_index", 0)

    if index < len(questions):
        answers.append({"question": questions[index], "answer": answer})
        index += 1

    await state.update_data(followup_answers=answers, followup_index=index)

    if index < len(questions):
        await message.answer(questions[index])
        return

    await state.set_state(ApplicationStates.waiting_description)
    await message.answer("Теперь кратко опишите проблему одним сообщением.")


@router.message(ApplicationStates.waiting_description)
async def handle_description(message: Message, state: FSMContext) -> None:
    description = (message.text or "").strip()
    if not description:
        await message.answer("Пожалуйста, отправьте описание текстом.")
        return

    await state.update_data(description=description)
    await state.set_state(ApplicationStates.waiting_has_documents)
    await message.answer(
        "Есть ли у вас документы, которые готовы к отправке уже сейчас?",
        reply_markup=yes_no_keyboard("has_docs"),
    )


@router.callback_query(F.data.startswith("has_docs:"))
async def handle_has_documents(callback: CallbackQuery, state: FSMContext) -> None:
    value = callback.data.split(":")[1]
    await state.update_data(has_documents=value == "yes")
    await state.set_state(ApplicationStates.waiting_priority)
    await callback.message.answer(
        "Укажите срочность обращения.",
        reply_markup=priority_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("priority:"))
async def handle_priority(
    callback: CallbackQuery,
    state: FSMContext,
    current_user: User | None,
    session_factory: async_sessionmaker[AsyncSession],
    bot,
    settings,
) -> None:
    priority = callback.data.split(":")[1]
    if current_user is None:
        await callback.answer("Пользователь не найден.", show_alert=True)
        return

    data = await state.get_data()
    answers = data.get("followup_answers", [])
    extra_data = "\n".join(
        [f"{item['question']}\nОтвет: {item['answer']}" for item in answers]
    ) or None

    async with session_factory() as session:
        application = await crud.create_application(
            session,
            user_id=current_user.id,
            category=data["category"],
            description=data["description"],
            extra_data=extra_data,
            priority=priority,
            subcategory=None,
        )
        if data.get("has_documents"):
            application.status = ApplicationStatus.WAITING_DOCUMENTS.value
            await session.commit()

        await crud.add_audit_log(
            session,
            actor_id=current_user.id,
            action="create_application",
            entity_type="application",
            entity_id=application.id,
            details=f"Создано обращение {application.application_number}",
        )

    notify_text = (
        "<b>Новая заявка</b>\n"
        f"Номер: {application.application_number}\n"
        f"Категория: {CATEGORY_TITLES.get(application.category, application.category)}\n"
        f"Клиент: {application.user.full_name or 'Не указан'}\n"
        f"Телефон: {application.user.phone or 'Не указан'}\n"
        f"Срочность: {PRIORITY_TITLES.get(application.priority, application.priority)}"
    )
    await notify_roles(
        bot,
        session_factory,
        text=notify_text,
        roles=[UserRole.OPERATOR.value, UserRole.ADMIN.value, UserRole.SUPERADMIN.value, UserRole.LAWYER.value],
        extra_ids=settings.admin_ids,
    )

    await state.clear()
    answer_text = (
        f"Ваша заявка <b>{application.application_number}</b> успешно зарегистрирована.\n"
        "Наш специалист свяжется с вами после проверки."
    )
    if data.get("has_documents"):
        answer_text += "\n\nВы указали, что документы уже готовы. Их можно отправить сразу через кнопку «Загрузить документы»."
    await callback.message.answer(answer_text)
    await callback.message.answer(format_application_card(application))
    await callback.answer()
