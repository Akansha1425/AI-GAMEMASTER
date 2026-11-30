"""Manual save/load endpoints for the UI."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from ..core.game_service import SnapshotNotFound
from ..core.state_manager import to_state_view
from ..models.responses import NewGameResponse, SaveResponse, SessionLookupResponse
from ..persistence.repository import SessionNotFound

router = APIRouter(prefix="/api", tags=["sessions"])

_SESSION_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"
_SLOT_PATTERN = r"^[A-Za-z0-9_-]{1,32}$"


class SaveRequest(BaseModel):
    session_id: str = Field(pattern=_SESSION_PATTERN)
    slot: str = Field(default="manual", pattern=_SLOT_PATTERN)


@router.get("/session", response_model=SessionLookupResponse)
def find_session(
    request: Request,
    session_id: str = Query(pattern=_SESSION_PATTERN),
) -> SessionLookupResponse:
    """Allow the UI to restore a session without treating a first visit as an error."""
    service = request.app.state.game_service
    try:
        state = service.get_state(session_id)
    except SessionNotFound:
        return SessionLookupResponse(exists=False)
    return SessionLookupResponse(exists=True, state=to_state_view(state))


@router.post("/save", response_model=SaveResponse)
def save_game(request_body: SaveRequest, request: Request) -> SaveResponse:
    service = request.app.state.game_service
    try:
        service.save_snapshot(request_body.session_id, request_body.slot)
    except SessionNotFound as exc:
        raise HTTPException(status_code=404, detail="Unknown session") from exc
    return SaveResponse(slot=request_body.slot)


@router.post("/load", response_model=NewGameResponse)
def load_game(request_body: SaveRequest, request: Request) -> NewGameResponse:
    service = request.app.state.game_service
    try:
        state = service.load_snapshot(request_body.session_id, request_body.slot)
    except SessionNotFound as exc:
        raise HTTPException(status_code=404, detail="Unknown session") from exc
    except SnapshotNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return NewGameResponse(state=to_state_view(state))
