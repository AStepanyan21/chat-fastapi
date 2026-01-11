from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.jwt_service import UserTokenPayload
from app.schemas.base_event import WebSocketEvent
from app.schemas.ws_payloads import MessageReadRequest
from app.services.group_service import GroupService
from app.services.message_service import MessageService
from app.services.socket_event_service import SocketEventService
from app.dependencies.services import get_socket_event_service


async def handle_read(
    raw_event: WebSocketEvent,
    user: UserTokenPayload,
    db: AsyncSession,
):
    event = WebSocketEvent[MessageReadRequest](**raw_event.model_dump())

    # Create services with db session
    group_service = GroupService(db)
    socket_service = get_socket_event_service()
    message_service = MessageService(db, group_service, socket_service)

    await message_service.mark_as_read(
        message_id=event.data.message_id, user_id=UUID(user.sub)
    )
