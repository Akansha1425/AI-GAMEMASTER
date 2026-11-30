import { useCallback, useEffect, useRef, useState } from "react";
import { api, makeSessionId } from "../api";
import type { DebugPayload, GameStatus, LogEntry, LogKind, StateView, WorldMetadata } from "../types";

const SESSION_KEY = "lost-beacon-session";
const SESSION_PATTERN = /^[A-Za-z0-9_-]{1,64}$/;
const MAX_LOG_ENTRIES = 120;

function storedSessionId(): string | null {
  try {
    const value = window.localStorage.getItem(SESSION_KEY);
    return value && SESSION_PATTERN.test(value) ? value : null;
  } catch {
    return null;
  }
}

function rememberSessionId(id: string): void {
  try {
    window.localStorage.setItem(SESSION_KEY, id);
  } catch {
    /* Browsers with disabled storage can still play in memory. */
  }
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

export function useGame() {
  const sessionRef = useRef<string>("");
  if (!sessionRef.current) {
    sessionRef.current = storedSessionId() ?? makeSessionId();
  }
  const initializedRef = useRef(false);
  const logIdRef = useRef(0);

  const [sessionId, setSessionId] = useState(sessionRef.current);
  const [world, setWorld] = useState<WorldMetadata | null>(null);
  const [state, setState] = useState<StateView | null>(null);
  const [log, setLog] = useState<LogEntry[]>([]);
  const [debug, setDebug] = useState<DebugPayload | null>(null);
  const [chronologyKey, setChronologyKey] = useState(0);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const append = useCallback((kind: LogKind, text: string, label?: string) => {
    logIdRef.current += 1;
    const entry: LogEntry = { id: logIdRef.current, kind, text, label };
    setLog((previous) => [...previous, entry].slice(-MAX_LOG_ENTRIES));
  }, []);

  const describeLocation = useCallback(
    (current: StateView, metadata: WorldMetadata | null) => {
      const room = metadata?.rooms[current.room];
      append(
        "system",
        room?.description ?? `You are in ${current.room.replaceAll("_", " ")}.`,
        room?.name ?? "Location",
      );
      if (current.status !== "playing") {
        append(
          "system",
          current.status === "won"
            ? "The beacon is lit. This story is complete."
            : "Your strength has failed. This story is over.",
          "Story ended",
        );
      }
    },
    [append],
  );

  const initialize = useCallback(async () => {
    setBusy(true);
    setError(null);
    rememberSessionId(sessionRef.current);
    try {
      const metadata = await api.world();
      setWorld(metadata);

      let restored = false;
      let current: StateView;
      const existing = await api.session(sessionRef.current);
      if (existing.exists && existing.state) {
        current = existing.state;
        restored = true;
      } else {
        const created = await api.newGame(sessionRef.current);
        current = created.state;
        await api.save(sessionRef.current, "auto").catch(() => undefined);
      }

      setState(current);
      append("system", restored ? "Previous session restored." : "A new story begins.", "Session");
      describeLocation(current, metadata);
    } catch (cause) {
      const message = errorMessage(cause);
      setError(message);
      append("error", message, "Startup failed");
    } finally {
      setBusy(false);
    }
  }, [append, describeLocation]);

  useEffect(() => {
    if (initializedRef.current) return;
    initializedRef.current = true;
    void initialize();
  }, [initialize]);

  const send = useCallback(
    async (rawInput: string) => {
      const input = rawInput.trim();
      if (!input || busy || !state || state.status !== "playing") return;

      setBusy(true);
      setError(null);
      append("player", input, "You");

      try {
        const response = await api.turn(sessionRef.current, input);
        // The backend response is authoritative, including after rejections.
        setState(response.state);
        setDebug(response.debug);
        if (response.needs_clarification) {
          append("clarification", response.narration, "Clarification needed");
        } else {
          append("narrator", response.narration, "Game master");
          const rejected = response.actions.filter((action) => !action.valid);
          if (rejected.length > 0) {
            append(
              "rejection",
              rejected.map((action) => action.reason ?? `${action.type} was rejected`).join("\n"),
              "Action rejected",
            );
          }
        }
        await api.save(sessionRef.current, "auto").catch(() => undefined);
      } catch (cause) {
        const message = errorMessage(cause);
        setError(message);
        append("error", message, "Request failed");
        // A failed request may still have reached the backend. Always re-read
        // authoritative state so the UI cannot keep showing an optimistic view.
        try {
          const latest = await api.session(sessionRef.current);
          if (latest.state) setState(latest.state);
        } catch {
          /* Keep the last known state if the backend is still unavailable. */
        }
      } finally {
        setBusy(false);
      }
    },
    [append, busy, state],
  );

  const startNew = useCallback(async () => {
    setBusy(true);
    setError(null);
    const nextId = makeSessionId();

    try {
      const metadata = world ?? (await api.world());
      const created = await api.newGame(nextId);
      // Commit the session only after creation succeeds; a failed New Game must
      // leave the player's current session, chronology and history intact.
      sessionRef.current = nextId;
      setSessionId(nextId);
      rememberSessionId(nextId);
      setLog([]);
      setDebug(null);
      setChronologyKey((key) => key + 1);
      setWorld(metadata);
      setState(created.state);
      await api.save(nextId, "auto").catch(() => undefined);
      append("system", "A new story begins.", "Session");
      describeLocation(created.state, metadata);
    } catch (cause) {
      const message = errorMessage(cause);
      setError(message);
      append("error", message, "New game failed");
    } finally {
      setBusy(false);
    }
  }, [append, describeLocation, world]);

  const saveManual = useCallback(async () => {
    try {
      await api.save(sessionRef.current, "manual");
      append("system", "Progress saved to the manual slot.", "Saved");
    } catch (cause) {
      const message = errorMessage(cause);
      setError(message);
      append("error", message, "Save failed");
    }
  }, [append]);

  const loadManual = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      const loaded = await api.load(sessionRef.current, "manual");
      setState(loaded.state);
      setDebug(null);
      setLog([]);
      setChronologyKey((key) => key + 1);
      await api.save(sessionRef.current, "auto").catch(() => undefined);
      append("system", "Manual save restored.", "Loaded");
      describeLocation(loaded.state, world);
    } catch (cause) {
      const message = errorMessage(cause);
      setError(message);
      append("error", message, "Load failed");
    } finally {
      setBusy(false);
    }
  }, [append, describeLocation, world]);

  return {
    sessionId,
    world,
    state,
    log,
    debug,
    chronologyKey,
    busy,
    error,
    status: (state?.status ?? "playing") as GameStatus,
    canAct: Boolean(state && state.status === "playing" && !busy),
    send,
    startNew,
    saveManual,
    loadManual,
  };
}
