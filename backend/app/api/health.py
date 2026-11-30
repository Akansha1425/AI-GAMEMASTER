"""Health endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Request

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@router.get("/world")
def world_metadata(request: Request) -> dict[str, object]:
    """Read-only presentation metadata sourced from world.yaml."""
    service = request.app.state.game_service
    world = service.world
    return {
        "title": world.title,
        "tagline": world.tagline,
        "mode": service.settings.mode,
        "max_health": world.starting["max_health"],
        "inventory_capacity": world.starting["inventory_capacity"],
        "rooms": {
            room_id: {"name": room.name, "description": room.description}
            for room_id, room in world.rooms.items()
        },
        "items": {item_id: item.name for item_id, item in world.items.items()},
    }
