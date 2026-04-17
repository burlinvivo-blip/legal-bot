from __future__ import annotations

from app.database import crud


async def open_access(session, *, user_id: int, access_type: str, opened_by: int | None):
    return await crud.open_service_access(
        session,
        user_id=user_id,
        access_type=access_type,
        opened_by=opened_by,
    )


async def close_access(session, *, user_id: int, access_type: str, closed_by: int | None):
    return await crud.close_service_access(
        session,
        user_id=user_id,
        access_type=access_type,
        closed_by=closed_by,
    )
