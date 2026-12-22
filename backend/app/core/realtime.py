from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from collections import defaultdict

from fastapi import WebSocket

from app.core.config import settings

logger = logging.getLogger(__name__)

try:
    from redis import asyncio as redis_async
except ImportError:  # pragma: no cover
    redis_async = None

CHANNEL_PREFIX = "fleetflow:tracking:"


class TrackingHub:
    """Fan-out of tracking events to WebSocket clients.

    Each process keeps its own WebSocket connections. When Redis is available,
    events are published to a Redis channel and every process forwards them to
    its local clients, which makes the architecture horizontally scalable.
    """

    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)
        self._redis = None
        self._listener_task: asyncio.Task | None = None

    async def startup(self) -> None:
        if redis_async is None:
            return
        try:
            self._redis = redis_async.from_url(settings.redis_url, decode_responses=True)
            await self._redis.ping()
        except Exception:
            self._redis = None
            logger.info("Redis unavailable; tracking hub runs in single-process mode")
            return
        self._listener_task = asyncio.create_task(self._listen())

    async def shutdown(self) -> None:
        if self._listener_task:
            self._listener_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._listener_task
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None

    async def _listen(self) -> None:
        pubsub = self._redis.pubsub()
        await pubsub.psubscribe(f"{CHANNEL_PREFIX}*")
        try:
            async for message in pubsub.listen():
                if message.get("type") != "pmessage":
                    continue
                channel = message["channel"]
                company_id = channel.rsplit(":", 1)[-1]
                try:
                    payload = json.loads(message["data"])
                except (TypeError, ValueError):
                    continue
                await self._broadcast_local(company_id, payload)
        finally:
            await pubsub.aclose()

    async def connect(self, websocket: WebSocket, company_id: str) -> None:
        await websocket.accept()
        self._connections[company_id].add(websocket)

    def disconnect(self, websocket: WebSocket, company_id: str) -> None:
        self._connections[company_id].discard(websocket)
        if not self._connections[company_id]:
            self._connections.pop(company_id, None)

    async def _broadcast_local(self, company_id: str, payload: dict) -> None:
        dead: list[WebSocket] = []
        for ws in list(self._connections.get(company_id, ())):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws, company_id)

    async def publish(self, company_id: str, payload: dict) -> None:
        if self._redis is not None:
            await self._redis.publish(f"{CHANNEL_PREFIX}{company_id}", json.dumps(payload, default=str))
            return
        await self._broadcast_local(company_id, payload)


tracking_hub = TrackingHub()
