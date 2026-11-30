import type { SessionLookupResponse, StateView, TurnResponse, WorldMetadata } from "./types";

const JSON_HEADERS = { "Content-Type": "application/json" } as const;

function formatDetail(value: unknown): string {
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map(formatDetail).join("; ");
  if (value && typeof value === "object") {
    const detail = value as { loc?: unknown; msg?: unknown; detail?: unknown };
    if (detail.msg !== undefined) {
      const location = Array.isArray(detail.loc) ? `${detail.loc.join(".")}: ` : "";
      return `${location}${formatDetail(detail.msg)}`;
    }
    if (detail.detail !== undefined) return formatDetail(detail.detail);
    return JSON.stringify(value);
  }
  return String(value);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as {
        detail?: unknown;
        fields?: Array<{ location?: unknown; message?: unknown }>;
      };
      if (Array.isArray(body.fields)) {
        const fields = body.fields.map((field) => {
          const location = Array.isArray(field.location) ? `${field.location.join(".")}: ` : "";
          return `${location}${formatDetail(field.message ?? "Invalid value")}`;
        });
        detail = `Invalid request: ${fields.join("; ")}`;
      } else if (body.detail !== undefined) {
        detail = formatDetail(body.detail);
      }
    } catch {
      /* The error body is optional; keep the status-based message. */
    }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

function post<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify(body),
  });
}

export const api = {
  world: () => request<WorldMetadata>("/api/world"),
  health: () => request<{ ok: boolean }>("/api/health"),
  session: (sessionId: string) =>
    request<SessionLookupResponse>(`/api/session?session_id=${encodeURIComponent(sessionId)}`),
  newGame: (sessionId: string) =>
    post<{ state: StateView }>("/api/new", { session_id: sessionId }),
  turn: (sessionId: string, input: string) =>
    post<TurnResponse>("/api/turn", { session_id: sessionId, input }),
  save: (sessionId: string, slot: string) =>
    post<{ ok: boolean; slot: string }>("/api/save", { session_id: sessionId, slot }),
  load: (sessionId: string, slot: string) =>
    post<{ state: StateView }>("/api/load", { session_id: sessionId, slot }),
};

export function makeSessionId(): string {
  const random =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
  return `player-${random}`;
}
