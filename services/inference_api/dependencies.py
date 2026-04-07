"""FastAPI dependencies — shared state for the inference API."""

import asyncio
import json
from typing import Any, Callable

from fastapi import WebSocket

from packages.config_system.schema import CustomerProfile
from packages.config_system.loader import load_profile, load_all_profiles
from packages.config_system.defaults import DEFAULT_PROFILE
from services.inference_api.pipeline import InspectionPipeline


class EventBus:
    """Simple pub/sub event bus for decoupled communication."""

    def __init__(self):
        self._listeners: dict[str, list[Callable]] = {}

    def on(self, event: str, callback: Callable):
        self._listeners.setdefault(event, []).append(callback)

    def off(self, event: str, callback: Callable):
        if event in self._listeners:
            self._listeners[event] = [cb for cb in self._listeners[event] if cb is not callback]

    def emit(self, event: str, data: Any = None):
        for cb in self._listeners.get(event, []):
            try:
                cb(data)
            except Exception:
                pass


class ConnectionManager:
    """WebSocket connection manager — tracks and broadcasts to all clients."""

    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        """Send JSON message to all connected clients."""
        text = json.dumps(message)
        stale = []
        for conn in self.active_connections:
            try:
                await conn.send_text(text)
            except Exception:
                stale.append(conn)
        for conn in stale:
            self.disconnect(conn)

    def broadcast_sync(self, message: dict):
        """Synchronous wrapper for broadcasting (called from sync code)."""
        try:
            loop = asyncio.get_running_loop()
            asyncio.ensure_future(self.broadcast(message))
        except RuntimeError:
            # No running loop — create a new one (fallback)
            try:
                loop = asyncio.new_event_loop()
                loop.run_until_complete(self.broadcast(message))
                loop.close()
            except Exception:
                pass


class AppState:
    """Shared application state (singleton)."""

    def __init__(self):
        self._active_profile: CustomerProfile = DEFAULT_PROFILE
        self._pipeline: InspectionPipeline = InspectionPipeline(self._active_profile)
        self._profiles: dict[str, CustomerProfile] = {}
        self.event_bus = EventBus()
        self.ws_manager = ConnectionManager()
        self._load_profiles()

        # Wire event bus → WebSocket broadcast
        self.event_bus.on("inspection_result", self._on_inspection_result)

    def _on_inspection_result(self, record_data: dict):
        """Broadcast new inspection result to all WebSocket clients."""
        self.ws_manager.broadcast_sync({
            "type": "inspection_result",
            "data": record_data,
        })

    def _load_profiles(self):
        self._profiles = load_all_profiles("configs")
        if self._active_profile.customer_id not in self._profiles:
            self._profiles[self._active_profile.customer_id] = self._active_profile

    @property
    def profile(self) -> CustomerProfile:
        return self._active_profile

    @property
    def pipeline(self) -> InspectionPipeline:
        return self._pipeline

    @property
    def profiles(self) -> dict[str, CustomerProfile]:
        return self._profiles

    def set_active_profile(self, profile_id: str) -> CustomerProfile:
        if profile_id not in self._profiles:
            raise ValueError(f"Profile '{profile_id}' not found. Available: {list(self._profiles.keys())}")
        self._active_profile = self._profiles[profile_id]
        self._pipeline = InspectionPipeline(self._active_profile)
        return self._active_profile


# Global app state
app_state = AppState()
