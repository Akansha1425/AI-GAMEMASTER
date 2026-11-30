export type ActionType =
  | "move"
  | "take"
  | "drop"
  | "use"
  | "talk"
  | "trade"
  | "look"
  | "inventory";

export type GameStatus = "playing" | "won" | "lost";

export interface StateView {
  room: string;
  inventory: string[];
  health: number;
  coins: number;
  flags: Record<string, boolean>;
  status: GameStatus;
}

export interface ProposedAction {
  type: ActionType;
  args: Record<string, unknown>;
}

export interface ActionResult extends ProposedAction {
  valid: boolean;
  reason: string | null;
}

export interface DebugPayload {
  mode: "mock" | "llm";
  model: string;
  turn: number;
  raw_parser_response: string | null;
  parsed_actions: ProposedAction[];
  action_results?: ActionResult[];
  parser_latency_s: number;
  engine_latency_s: number;
  parser_error: string | null;
  ended?: boolean;
}

export interface TurnResponse {
  narration: string;
  actions: ActionResult[];
  needs_clarification: boolean;
  state: StateView;
  debug: DebugPayload | null;
}

export interface SessionLookupResponse {
  exists: boolean;
  state: StateView | null;
}

export interface WorldMetadata {
  title: string;
  tagline: string;
  mode: "mock" | "llm";
  rooms: Record<string, { name: string; description: string }>;
  items: Record<string, string>;
}

export type LogKind = "player" | "narrator" | "system" | "error";

export interface LogEntry {
  id: number;
  kind: LogKind;
  text: string;
  label?: string;
}
