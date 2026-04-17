from __future__ import annotations

from aiogram.filters import Filter
from aiogram.types import TelegramObject

from app.database.models import User


class RoleFilter(Filter):
    def __init__(self, *roles: str):
        self.roles = set(roles)

    async def __call__(self, event: TelegramObject, current_user: User | None = None) -> bool:
        if current_user is None:
            return False
        return current_user.role in self.roles
