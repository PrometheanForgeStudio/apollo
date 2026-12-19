"use client";

import { Copy, Play } from "lucide-react";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { usePoll } from "@/hooks/use-poll";
import { buildArgs, shellLine } from "@/lib/argv";
import type { CliCommand, CliOption, FormValues, Job } from "@/lib/types";

const NONE = "__default__";

export function initialValues(command: CliCommand, prefill: FormValues = {}): FormValues {
  const values: FormValues = {};
  for (const opt of command.options) {
    if (opt.kind === "flag") values[opt.dest] = opt.default === true;
    else if (opt.default !== null && opt.default !== undefined && !Array.isArray(opt.default)) values[opt.dest] = String(opt.default);
    else values[opt.dest] = "";
  }
  return { ...values, ...prefill };
}

function label(opt: CliOption): string {
  const raw = opt.flag ?? opt.dest;
  return raw.replace(/^--/, "").replace(/[_-]/g, " ");
}

function OptionField({ opt, value, onChange, manifests }: { opt: CliOption; value: string | boolean; onChange: (v: string | boolean) => void; manifests: string[] }) {
  const id = `opt-${opt.dest}`;
  if (opt.kind === "flag") {
    return (
      <div className="flex items-start justify-between gap-4 rounded-md border bg-card/40 px-3 py-2">
        <div className="grid gap-0.5">
          <Label htmlFor={id} className="font-mono text-xs">{opt.flag}</Label>
          {opt.help && <p className="text-xs text-muted-foreground">{opt.help}</p>}
        </div>
        <Switch id={id} checked={value === true} onCheckedChange={onChange} />
      </div>
    );
  }
  const text = typeof value === "string" ? value : "";
  let control: React.ReactNode;
  if (opt.choices) {
    control = (
      <Select value={text || NONE} onValueChange={(v) => onChange(v === NONE ? "" : v)}>
        <SelectTrigger id={id} className="w-full"><SelectValue /></SelectTrigger>
        <SelectContent>
          {!opt.required && <SelectItem value={NONE}>(not set)</SelectItem>}
          {opt.choices.map((c) => <SelectItem key={String(c)} value={String(c)}>{String(c)}</SelectItem>)}
        </SelectContent>
      </Select>
    );
  } else if (opt.dest === "manifest" && manifests.length) {
    control = (
      <Select value={text || NONE} onValueChange={(v) => onChange(v === NONE ? "" : v)}>
        <SelectTrigger id={id} className="w-full font-mono text-xs"><SelectValue placeholder="Pick a manifest" /></SelectTrigger>
        <SelectContent>
          <SelectItem value={NONE}>(pick a manifest)</SelectItem>
          {manifests.map((m) => <SelectItem key={m} value={m} className="font-mono text-xs">{m}</SelectItem>)}
        </SelectContent>
      </Select>
    );
  } else if (["prompt", "brief", "evidence", "text", "description"].includes(opt.dest)) {
    control = <Textarea id={id} value={text} rows={3} onChange={(e) => onChange(e.target.value)} placeholder={opt.help ?? ""} />;
  } else {
    const placeholder = typeof opt.nargs === "number" ? (Array.isArray(opt.metavar) ? opt.metavar.join(" ") : `${opt.nargs} values`) : opt.kind === "number" ? "number" : "";
    control = <Input id={id} value={text} inputMode={opt.kind === "number" ? "decimal" : undefined} placeholder={placeholder} onChange={(e) => onChange(e.target.value)} className={opt.kind === "number" ? "font-mono" : ""} />;
  }
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id} className="flex items-center gap-2">
        <span className="capitalize">{label(opt)}</span>
        {opt.required && <span className="text-[10px] text-primary">required</span>}
        <span className="ml-auto font-mono text-[10px] text-muted-foreground">{opt.flag ?? "positional"}</span>
      </Label>
      {control}
      {opt.help && <p className="text-xs text-muted-foreground">{opt.help}</p>}
    </div>
  );
}

/** A form for one `python -m tools` command. Runs it as a job and opens the job. Give it a `key` that changes with the command and prefill. */
export function CommandForm({
  command,
  prefill,
  onStarted,
  compact = false,
  runLabel = "Run",
}: {
  command: CliCommand;
  prefill?: FormValues;
  onStarted?: (job: Job) => void;
  compact?: boolean;
  runLabel?: string;
}) {
  const router = useRouter();
  const [values, setValues] = useState<FormValues>(() => initialValues(command, prefill));
  const [busy, setBusy] = useState(false);
  const { data: manifests } = usePoll<string[]>(command.options.some((o) => o.dest === "manifest") ? "/api/manifests" : null, 0);
  const { data: jobs } = usePoll<Job[]>("/api/jobs?kind=tool&limit=20", 5000);
  const running = jobs?.filter((j) => j.status === "running") ?? [];

  const preview = useMemo(() => {
    try {
      return { line: shellLine(buildArgs(command, values)), error: null };
    } catch (e) {
      return { line: shellLine(command.path), error: (e as Error).message };
    }
  }, [command, values]);

  const main = command.options.filter((o) => o.positional || o.required);
  const more = command.options.filter((o) => !o.positional && !o.required);
  const moreFields = more.filter((o) => o.kind !== "flag");
  const moreFlags = more.filter((o) => o.kind === "flag");

  async function run() {
    if (preview.error) return toast.error(preview.error);
    setBusy(true);
    try {
      const res = await fetch("/api/jobs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ command: command.path, values }) });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error);
      toast.success("Started", { description: body.title });
      if (onStarted) onStarted(body);
      else router.push(`/jobs/${body.id}`);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const set = (dest: string) => (v: string | boolean) => setValues((prev) => ({ ...prev, [dest]: v }));

  return (
    <div className="grid gap-4">
      {main.map((o) => <OptionField key={o.dest} opt={o} value={values[o.dest]} onChange={set(o.dest)} manifests={manifests ?? []} />)}
      {more.length > 0 && (
        <Collapsible defaultOpen={!compact && main.length === 0}>
          <CollapsibleTrigger asChild>
            <Button variant="ghost" size="sm" className="-ml-2 text-muted-foreground">Options ({more.length})</Button>
          </CollapsibleTrigger>
          <CollapsibleContent className="grid gap-4 pt-2">
            {moreFields.length > 0 && <div className="grid gap-4 md:grid-cols-2">{moreFields.map((o) => <OptionField key={o.dest} opt={o} value={values[o.dest]} onChange={set(o.dest)} manifests={manifests ?? []} />)}</div>}
            {moreFlags.length > 0 && <div className="grid gap-2 md:grid-cols-2">{moreFlags.map((o) => <OptionField key={o.dest} opt={o} value={values[o.dest]} onChange={set(o.dest)} manifests={manifests ?? []} />)}</div>}
          </CollapsibleContent>
        </Collapsible>
      )}
      <div className="grid gap-2 rounded-md border bg-muted/30 p-3">
        <div className="flex items-start gap-2">
          <code className="flex-1 font-mono text-xs break-all text-muted-foreground">{preview.line}</code>
          <Button variant="ghost" size="icon" className="size-7" title="Copy the command" onClick={() => navigator.clipboard.writeText(preview.line).then(() => toast("Copied"))}>
            <Copy className="size-3.5" />
          </Button>
        </div>
        {preview.error && <p className="text-xs text-amber-300">{preview.error}</p>}
        {running.length > 0 && (
          <p className="text-xs text-amber-300">
            {running.length} tool job{running.length > 1 ? "s are" : " is"} running. Generation on the 16 GB Mac should run one at a time.
          </p>
        )}
        <div>
          <Button onClick={run} disabled={busy || !!preview.error}>
            <Play /> {runLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}
