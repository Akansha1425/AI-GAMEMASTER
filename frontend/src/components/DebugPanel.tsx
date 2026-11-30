import { Bug, Clock3, Cpu, Terminal } from "lucide-react";
import type { ActionResult, DebugPayload, ProposedAction } from "../types";

interface DebugPanelProps {
  debug: DebugPayload | null;
  open: boolean;
}

function argsText(args: Record<string, unknown>): string {
  const entries = Object.entries(args);
  if (entries.length === 0) return "{}";
  return entries.map(([key, value]) => `${key}=${JSON.stringify(value)}`).join(", ");
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2">
      <div className="eyebrow mb-1">{label}</div>
      <div className="break-words font-mono text-xs text-parchment-100">{value}</div>
    </div>
  );
}

function seconds(value: number | undefined): string {
  return typeof value === "number" && Number.isFinite(value) ? `${value.toFixed(4)}s` : "n/a";
}

function ActionList({
  title,
  rows,
}: {
  title: string;
  rows: Array<ProposedAction | ActionResult>;
}) {
  return (
    <div>
      <div className="eyebrow mb-2">{title}</div>
      <div className="scroll-fine max-h-40 space-y-1.5 overflow-y-auto">
        {rows.map((action, index) => (
          <div
            key={`${title}-${action.type}-${index}`}
            className="flex flex-wrap items-center gap-2 rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2 font-mono text-[11px]"
          >
            <span className="text-gold-300">{action.type}</span>
            <span className="text-parchment-500">{argsText(action.args)}</span>
            {"valid" in action && (
              <span className={action.valid ? "ml-auto text-moss" : "ml-auto text-ember"}>
                {action.valid
                  ? "accepted"
                  : "reason" in action
                    ? action.reason ?? "rejected"
                    : "rejected"}
              </span>
            )}
          </div>
        ))}
        {rows.length === 0 && <p className="text-xs text-parchment-500">None.</p>}
      </div>
    </div>
  );
}

export function DebugPanel({ debug, open }: DebugPanelProps) {
  if (!open) return null;

  const parsed = debug?.parsed_actions ?? [];
  const validated = debug?.action_results ?? [];
  const rejected = validated.filter((action) => !action.valid);
  const engineResults = debug?.engine_results ?? [];

  return (
    <section className="panel p-4 sm:p-5">
      <div className="eyebrow mb-3 flex items-center gap-2">
        <Bug size={13} /> Turn inspector
      </div>

      {!debug ? (
        <p className="text-xs text-parchment-500">No turn has been processed yet.</p>
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <Metric label="Mode" value={debug.mode ?? "n/a"} />
            <Metric label="Model" value={debug.model ?? "n/a"} />
            <Metric label="Turn" value={debug.turn === undefined ? "n/a" : String(debug.turn)} />
            <Metric
              label="Clarification"
              value={debug.needs_clarification === undefined ? "n/a" : String(debug.needs_clarification)}
            />
          </div>

          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 text-xs text-parchment-300">
              <Terminal size={13} /> {parsed.length} proposed
            </div>
            <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 text-xs text-parchment-300">
              <Cpu size={13} /> {validated.length} validated
            </div>
            <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 text-xs text-parchment-300">
              <Clock3 size={13} /> parse {seconds(debug.parser_latency_s)}
            </div>
            <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 text-xs text-parchment-300">
              <Clock3 size={13} /> engine {seconds(debug.engine_latency_s)}
            </div>
            <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 text-xs text-parchment-300">
              <Clock3 size={13} /> narrator {seconds(debug.narrator_latency_s)}
            </div>
            <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 text-xs text-parchment-300">
              <Clock3 size={13} /> model {seconds(debug.model_latency_s)}
            </div>
            <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 text-xs text-parchment-300">
              <Clock3 size={13} /> total {seconds(debug.total_latency_s)}
            </div>
            <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 text-xs text-parchment-300">
              {rejected.length} rejected
            </div>
          </div>

          <div>
            <div className="eyebrow mb-2">Parser input</div>
            <pre className="scroll-fine max-h-20 overflow-auto whitespace-pre-wrap break-words rounded-lg border border-white/10 bg-ink-950/70 p-3 font-mono text-[11px] leading-relaxed text-parchment-300">
              {debug.input ?? "(not supplied)"}
            </pre>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <ActionList title="Parsed actions" rows={parsed} />
            <ActionList title="Validated actions" rows={validated} />
          </div>

          <ActionList title="Rejected actions and reasons" rows={rejected} />

          <div>
            <div className="eyebrow mb-2">Engine results</div>
            <div className="scroll-fine max-h-40 space-y-1.5 overflow-y-auto">
              {engineResults.map((result, index) => (
                <div
                  key={`${result.kind}-${index}`}
                  className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2 text-[11px]"
                >
                  <div className="font-mono text-gold-300">{result.kind}</div>
                  <div className="mt-1 text-parchment-300">{result.message}</div>
                  {result.details && Object.keys(result.details).length > 0 && (
                    <div className="mt-1 break-words font-mono text-parchment-500">
                      {Object.entries(result.details)
                        .map(([key, value]) => `${key}=${value}`)
                        .join(", ")}
                    </div>
                  )}
                </div>
              ))}
              {engineResults.length === 0 && (
                <p className="text-xs text-parchment-500">No engine results.</p>
              )}
            </div>
          </div>

          <div>
            <div className="eyebrow mb-2">Narrator output</div>
            <p className="whitespace-pre-wrap rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 text-xs leading-relaxed text-parchment-300">
              {debug.narration || "(none)"}
            </p>
          </div>

          {debug.raw_parser_response && (
            <div>
              <div className="eyebrow mb-2">Raw parser response</div>
              <pre className="scroll-fine max-h-32 overflow-auto whitespace-pre-wrap break-words rounded-lg border border-white/10 bg-ink-950/70 p-3 font-mono text-[11px] leading-relaxed text-parchment-500">
                {debug.raw_parser_response}
              </pre>
            </div>
          )}

          {debug.parser_error && (
            <p className="rounded-lg border border-ember/40 bg-ember/[0.08] px-3 py-2 text-xs text-ember">
              Parser error: {debug.parser_error}
            </p>
          )}
        </div>
      )}
    </section>
  );
}
