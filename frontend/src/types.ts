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

export interface EngineResult {
  kind: string;
  message: string;
  details?: Record<string, string>;
}

export interface DebugPayload {
  mode?: string;
  model?: string;
  turn?: number;
  input?: string;
  raw_parser_response?: string | null;
  parsed_actions?: ProposedAction[];
  action_results?: ActionResult[];
  engine_results?: EngineResult[];
  parser_latency_s?: number;
  engine_latency_s?: number;
  narrator_latency_s?: number;
  model_latency_s?: number;
  total_latency_s?: number;
  parser_error?: string | null;
  needs_clarification?: boolean;
  narration?: string;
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
  max_health?: number;
  inventory_capacity?: number;
  rooms: Record<string, { name: string; description: string }>;
  items: Record<string, string>;
}

export type LogKind = "player" | "narrator" | "system" | "error" | "clarification" | "rejection";

export interface LogEntry {
  id: number;
  kind: LogKind;
  text: string;
  label?: string;
}
