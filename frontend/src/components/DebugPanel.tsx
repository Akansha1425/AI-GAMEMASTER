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
      <div className="font-mono text-xs text-parchment-100">{value}</div>
    </div>
  );
}

export function DebugPanel({ debug, open }: DebugPanelProps) {
  if (!open) return null;

  const rows: Array<ProposedAction | ActionResult> = debug
    ? debug.action_results ?? debug.parsed_actions
    : [];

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
            <Metric label="Mode" value={debug.mode} />
            <Metric label="Model" value={debug.model} />
            <Metric label="Turn" value={String(debug.turn)} />
            <Metric label="Clarification" value={String(debug.parser_error !== null)} />
          </div>

          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 text-xs text-parchment-300">
              <Terminal size={13} /> {debug.parsed_actions.length} parsed
            </div>
            <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 text-xs text-parchment-300">
              <Cpu size={13} /> {debug.action_results?.length ?? 0} validated
            </div>
            <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 text-xs text-parchment-300">
              <Clock3 size={13} /> parse {debug.parser_latency_s.toFixed(4)}s
            </div>
            <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 text-xs text-parchment-300">
              <Clock3 size={13} /> engine {debug.engine_latency_s.toFixed(4)}s
            </div>
          </div>

          <div>
            <div className="eyebrow mb-2">AI proposal → deterministic decision</div>
            <div className="scroll-fine max-h-40 space-y-1.5 overflow-y-auto">
              {rows.map((action, index) => (
                <div
                  key={`${action.type}-${index}`}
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
              {rows.length === 0 && (
                <p className="text-xs text-parchment-500">No actions proposed.</p>
              )}
            </div>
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
