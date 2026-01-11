import logging
from typing import Dict

from fastapi import WebSocket

from app.ws.managers.base_singleton import SingletonMeta

logger = logging.getLogger("app")


class NotificationManager(metaclass=SingletonMeta):
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, user_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[user_id] = websocket

    def disconnect(self, user_id: str):
        self.active_connections.pop(user_id, None)

    async def send_to_user(self, user_id: str, message: dict):
        if user_id in self.active_connections:
            try:
                await self.active_connections[user_id].send_json(message)
            except Exception as e:
                logger.warning(f"Failed to send notification to user {user_id}: {e}")
                self.disconnect(user_id)
