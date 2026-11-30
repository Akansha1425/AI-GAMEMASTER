import { useState } from "react";
import { AlertTriangle, Bug } from "lucide-react";
import { CommandInput } from "./components/CommandInput";
import { DebugPanel } from "./components/DebugPanel";
import { Header } from "./components/Header";
import { NarrativeLog } from "./components/NarrativeLog";
import { StatusPanel } from "./components/StatusPanel";
import { useGame } from "./hooks/useGame";

export default function App() {
  const game = useGame();
  const [showDebug, setShowDebug] = useState(false);
  const title = game.world?.title ?? "THE LOST BEACON";
  const tagline = game.world?.tagline ?? "Find the light. Restore the beacon.";
  const mode = game.world?.mode ?? (game.debug?.mode === "llm" ? "llm" : "mock");

  return (
    <div className="min-h-screen">
      <div className="mx-auto flex min-h-screen max-w-[1440px] flex-col gap-5 p-4 sm:p-6 lg:p-8">
        <Header
          title={title}
          tagline={tagline}
          mode={mode}
          status={game.status}
          busy={game.busy}
          onNew={() => void game.startNew()}
          onSave={() => void game.saveManual()}
          onLoad={() => void game.loadManual()}
        />

        {game.error && (
          <div role="alert" aria-live="assertive" className="flex items-start gap-3 rounded-xl border border-ember/40 bg-ember/[0.08] px-4 py-3 text-sm text-ember">
            <AlertTriangle size={16} className="mt-0.5 shrink-0" />
            <span>{game.error}</span>
          </div>
        )}

        <main className="grid min-h-0 flex-1 gap-5 lg:grid-cols-[320px_minmax(0,1fr)]">
          <StatusPanel state={game.state} world={game.world} sessionId={game.sessionId} />

          <div className="flex min-h-[70vh] min-w-0 flex-col gap-4">
            <NarrativeLog log={game.log} busy={game.busy} />
            <CommandInput
              onSend={(input) => void game.send(input)}
              canAct={game.canAct}
              status={game.status}
              sessionId={game.sessionId}
              chronologyKey={game.chronologyKey}
            />
            <DebugPanel debug={game.debug} open={showDebug} />
          </div>
        </main>

        <footer className="flex flex-wrap items-center justify-between gap-3 px-1 text-[11px] text-parchment-500">
          <span>AI suggests. Backend validates. Rule engine decides. State store persists. AI narrates.</span>
          <button
            type="button"
            onClick={() => setShowDebug((value) => !value)}
            className="inline-flex items-center gap-1.5 rounded-md px-2 py-1 transition hover:bg-white/5 hover:text-parchment-100"
          >
            <Bug size={12} /> {showDebug ? "Hide" : "Show"} turn inspector
          </button>
        </footer>
      </div>
    </div>
  );
}
