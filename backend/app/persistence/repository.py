"""Repository for sessions and manual save slots."""

from __future__ import annotations

from sqlalchemy import create_engine, select

from ..models.game_state import GameState
from .database import build_session_factory
from .models import Base, SavedStateRow, SessionRow


class SessionNotFound(LookupError):
    """Raised when a turn references a session that has never been created."""


class GameRepository:
    def __init__(self, database_url: str, create_tables: bool = True) -> None:
        engine = create_engine(database_url, connect_args={"check_same_thread": False}, future=True)
        self._sessions = build_session_factory(engine)
        if create_tables:
            Base.metadata.create_all(engine)

    def get(self, session_id: str) -> GameState | None:
        with self._sessions() as db:
            row = db.get(SessionRow, session_id)
            return GameState.model_validate_json(row.state_json) if row else None

    def require(self, session_id: str) -> GameState:
        state = self.get(session_id)
        if state is None:
            raise SessionNotFound(session_id)
        return state

    def save(self, state: GameState) -> None:
        payload = state.model_dump_json()
        with self._sessions() as db:
            row = db.get(SessionRow, state.session_id)
            if row is None:
                db.add(SessionRow(session_id=state.session_id, state_json=payload))
            else:
                row.state_json = payload
            db.commit()

    def delete(self, session_id: str) -> None:
        with self._sessions() as db:
            row = db.get(SessionRow, session_id)
            if row is not None:
                db.delete(row)
                db.commit()

    def save_snapshot(self, session_id: str, slot: str, state: GameState) -> None:
        payload = state.model_dump_json()
        with self._sessions() as db:
            key = {"session_id": session_id, "slot": slot}
            row = db.get(SavedStateRow, key)
            if row is None:
                db.add(SavedStateRow(**key, state_json=payload))
            else:
                row.state_json = payload
            db.commit()

    def load_snapshot(self, session_id: str, slot: str) -> GameState | None:
        with self._sessions() as db:
            row = db.get(SavedStateRow, {"session_id": session_id, "slot": slot})
            return GameState.model_validate_json(row.state_json) if row else None

    def list_snapshots(self, session_id: str) -> list[str]:
        with self._sessions() as db:
            result = db.execute(
                select(SavedStateRow.slot).where(SavedStateRow.session_id == session_id)
            )
            return sorted(row[0] for row in result)
