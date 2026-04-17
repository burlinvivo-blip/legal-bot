from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class RegistrationStates(StatesGroup):
    full_name = State()
    phone = State()
    iin = State()
    city = State()


class ApplicationStates(StatesGroup):
    waiting_category = State()
    waiting_followup_answer = State()
    waiting_description = State()
    waiting_has_documents = State()
    waiting_priority = State()


class DocumentUploadStates(StatesGroup):
    waiting_application = State()
    waiting_file = State()


class ReceiptUploadStates(StatesGroup):
    waiting_application = State()
    waiting_file = State()


class ContactStates(StatesGroup):
    waiting_question = State()
    waiting_call_request = State()


class AdminStates(StatesGroup):
    waiting_message_to_client = State()
    waiting_internal_comment = State()
    waiting_access_type = State()
    waiting_employee_telegram_id = State()
    waiting_employee_full_name = State()
    waiting_requisite_data = State()
    waiting_faq_question = State()
    waiting_faq_answer = State()
