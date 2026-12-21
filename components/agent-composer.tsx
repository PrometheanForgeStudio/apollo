"use client";

import { Send } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { usePoll } from "@/hooks/use-poll";
import type { Integration } from "@/lib/server/integrations";
import { ROLES } from "@/lib/roles";
import { RUNNERS, runner } from "@/lib/runners";
import { cn } from "@/lib/utils";

const PREFS = "studio.agent.prefs";

/** Start a conversation with any of the agent programs, in any role. */
export function AgentComposer({ initialPrompt = "", initialRole, initialRunner, className }: { initialPrompt?: string; initialRole?: string; initialRunner?: string; className?: string }) {
  const router = useRouter();
  const [prompt, setPrompt] = useState(initialPrompt);
  const [runnerId, setRunnerId] = useState(initialRunner ?? "claude");
  const [role, setRole] = useState(initialRole ?? "assistant");
  const [model, setModel] = useState("opus");
  const [mode, setMode] = useState("auto");
  const [busy, setBusy] = useState(false);
  /** Compare: the same message to several agents at once. */
  const [compare, setCompare] = useState<string[]>([]);
  const { data: tools } = usePoll<Integration[]>("/api/integrations", 0);
  const installed = (id: string) => tools?.find((t) => t.id === `agent-${id}`)?.state !== "missing";

  // Remember the last choices per program. localStorage is only readable after mount.
  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(PREFS) ?? "{}");
      const r = initialRunner ?? saved.runner ?? "claude";
      // eslint-disable-next-line react-hooks/set-state-in-effect -- restoring saved choices after mount
      setRunnerId(r);
      setModel(saved[r]?.model ?? (r === "claude" ? "opus" : ""));
      setMode(saved[r]?.mode ?? runner(r).modes[0].id);
    } catch {
      /* first visit */
    }
  }, [initialRunner]);

  const r = runner(runnerId);
  function pickRunner(id: string) {
    const saved = JSON.parse(localStorage.getItem(PREFS) ?? "{}");
    setRunnerId(id);
    setModel(saved[id]?.model ?? (id === "claude" ? "opus" : ""));
    setMode(saved[id]?.mode ?? runner(id).modes[0].id);
  }

  async function start() {
    if (!prompt.trim()) return;
    setBusy(true);
    try {
      if (compare.length > 1) {
        const res = await fetch("/api/threads", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ prompt, runners: compare, role }),
        });
        const body = await res.json();
        if (!res.ok) throw new Error(body.error);
        router.push(`/agents/compare?group=${body.groupId}`);
        return;
      }
      const saved = JSON.parse(localStorage.getItem(PREFS) ?? "{}");
      localStorage.setItem(PREFS, JSON.stringify({ ...saved, runner: runnerId, [runnerId]: { model, mode } }));
      const res = await fetch("/api/threads", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt, runner: runnerId, role, model, mode }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error);
      router.push(`/agents/${body.id}`);
    } catch (e) {
      toast.error((e as Error).message);
      setBusy(false);
    }
  }

    return (
      <div className={cn("grid gap-4", className)}>
      <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
        {RUNNERS.map((x) => (
          <button
            key={x.id}
            type="button"
            onClick={() => pickRunner(x.id)}
            disabled={!installed(x.id)}
            className={`rounded-lg border p-3 text-left transition disabled:opacity-40 ${runnerId === x.id ? "border-primary bg-primary/10" : "hover:border-primary/40"}`}
          >
            <div className="text-sm font-medium">{x.name}</div>
            <div className="mt-0.5 line-clamp-2 text-xs text-muted-foreground">{installed(x.id) ? x.summary : "Not installed"}</div>
          </button>
        ))}
      </div>
      <div className="grid gap-3 md:grid-cols-3">
        <div className="grid gap-1.5">
          <Label>Role</Label>
          <Select value={role} onValueChange={setRole}>
            <SelectTrigger className="w-full"><SelectValue /></SelectTrigger>
            <SelectContent>
              {ROLES.map((x) => (
                <SelectItem key={x.id} value={x.id}>
                  {x.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <p className="text-xs text-muted-foreground">{ROLES.find((x) => x.id === role)?.summary}</p>
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="agent-model">Model</Label>
          <Input id="agent-model" value={model} onChange={(e) => setModel(e.target.value)} placeholder={`${r.name}'s default`} list="agent-models" className="font-mono text-sm" />
          <datalist id="agent-models">
            {r.models.map((m) => (
              <option key={m.id} value={m.id}>{m.name}</option>
            ))}
          </datalist>
          <p className="text-xs text-muted-foreground">Empty uses the program&apos;s own default</p>
        </div>
        <div className="grid gap-1.5">
          <Label>Permissions</Label>
          <Select value={mode} onValueChange={setMode}>
            <SelectTrigger className="w-full"><SelectValue /></SelectTrigger>
            <SelectContent>
              {r.modes.map((m) => (
                <SelectItem key={m.id} value={m.id}>{m.name}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <p className="text-xs text-muted-foreground">{r.modes.find((m) => m.id === mode)?.summary}</p>
        </div>
      </div>
      <Textarea
        value={prompt}
        onChange={(e) => setPrompt(e.target.value)}
        rows={6}
        placeholder="What should the agent do? For example: build the bronze brazier from its approved concept and prepare its review."
        onKeyDown={(e) => {
          if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) start();
        }}
      />
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
        <span className="text-xs text-muted-foreground">Compare: send the same message to</span>
        {RUNNERS.filter((x) => installed(x.id)).map((x) => (
          <label key={x.id} className="flex items-center gap-1.5 text-xs">
            <Checkbox
              checked={compare.includes(x.id)}
              onCheckedChange={(on) => setCompare((prev) => (on ? [...prev, x.id] : prev.filter((y) => y !== x.id)))}
            />
            {x.name}
          </label>
        ))}
      </div>
      <div className="flex items-center gap-3">
        {compare.length > 1 ? (
          <Button onClick={start} disabled={busy || !prompt.trim()}>
            <Send /> Send to {compare.length} agents
          </Button>
        ) : (
          <Button onClick={start} disabled={busy || !prompt.trim() || !r.modes.some((m) => m.id === mode)}>
            <Send /> Start with {r.name}
          </Button>
        )}
        <span className="text-xs text-muted-foreground">⌘↵ to send. It works in this repository and keeps going if you leave the page.</span>
      </div>
    </div>
  );
}
