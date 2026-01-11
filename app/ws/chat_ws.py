import logging
from uuid import UUID

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.dependencies.jwt import get_jwt_service
from app.dependencies.websockets import get_chat_manager
from app.db.session import async_session
from app.infrastructure.jwt_service import JWTService, UserTokenPayload
from app.schemas.base_event import WebSocketEvent
from app.ws.handlers import event_handlers
from app.ws.managers.chat_manager import ChatManager

router = APIRouter()
logger = logging.getLogger("app")


@router.websocket("/ws/chat/{chat_id}")
async def websocket_chat(
    chat_id: UUID,
    websocket: WebSocket,
    jwt_service: JWTService = Depends(get_jwt_service),
    manager: ChatManager = Depends(get_chat_manager),
):
    token = websocket.query_params.get("token")
    user_id: str | None = None

    try:
        user_data: UserTokenPayload = jwt_service.verify_token(token)
        user_id = user_data.sub
        
        # Accept WebSocket connection first (required before close/validation)
        await websocket.accept()
        
        # Validate chat access
        async with async_session() as db:
            from app.services.chat_service import ChatService
            chat_service = ChatService(db)
            chat = await chat_service.get_by_id(chat_id)
            if not chat:
                await websocket.close(code=1008, reason="Chat not found")
                return
            
            has_access = await chat_service.has_access_to_chat(chat, UUID(user_id))
            if not has_access:
                await websocket.close(code=1008, reason="Access denied")
                return
        
        # Add to manager's connections (connect already accepted)
        if str(chat_id) not in manager.active_connections:
            manager.active_connections[str(chat_id)] = {}
        manager.active_connections[str(chat_id)][user_id] = websocket

        while True:
            raw = await websocket.receive_json()
            base_event = WebSocketEvent[dict](**raw)

            handler = event_handlers.get(base_event.type)
            if handler:
                # Create db session for handler
                async with async_session() as db:
                    try:
                        await handler(
                            raw,
                            user_data,
                            db,
                        )
                        await db.commit()
                    except Exception:
                        await db.rollback()
                        raise
            else:
                logger.warning(f"Unknown WebSocket event type: {base_event.type}")

    except WebSocketDisconnect:
        if user_id:
            manager.disconnect(str(chat_id), user_id)
            logger.info(f"WebSocket disconnected: chat_id={chat_id}, user_id={user_id}")

    except Exception as e:
        logger.exception(f"WebSocket error: chat_id={chat_id}, error={e}")
        if user_id:
            manager.disconnect(str(chat_id), user_id)
        await websocket.close(code=1008)
