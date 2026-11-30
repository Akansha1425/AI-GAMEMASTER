"""New game and turn endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from ..ai.llm_client import LLMInvalidResponse, LLMUnavailable
from ..core.state_manager import to_state_view
from ..models.responses import NewGameResponse, TurnResponse
from ..persistence.repository import SessionNotFound

router = APIRouter(prefix="/api", tags=["game"])

_SESSION_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"


class SessionRequest(BaseModel):
    session_id: str = Field(pattern=_SESSION_PATTERN)


class TurnRequest(SessionRequest):
    input: str = Field(max_length=500)


@router.post("/new", response_model=NewGameResponse)
def new_game(request_body: SessionRequest, request: Request) -> NewGameResponse:
    service = request.app.state.game_service
    state = service.new_game(request_body.session_id)
    return NewGameResponse(state=to_state_view(state))


@router.post("/turn", response_model=TurnResponse)
async def turn(request_body: TurnRequest, request: Request) -> TurnResponse:
    service = request.app.state.game_service
    try:
        return await service.process_turn(request_body.session_id, request_body.input)
    except SessionNotFound as exc:
        raise HTTPException(status_code=404, detail="Unknown session") from exc
    except (LLMUnavailable, LLMInvalidResponse) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
