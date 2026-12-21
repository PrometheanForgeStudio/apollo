"use client";

import { Loader2, Upload } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { withProject } from "@/lib/project-client";
import type { ParamSpec } from "@/lib/studio-types";

export type ParamValues = Record<string, string>;

export function defaults(params: ParamSpec[]): ParamValues {
  return Object.fromEntries(params.map((p) => [p.name, p.default === null || p.default === undefined ? "" : String(p.default)]));
}

export function visible(p: ParamSpec, values: ParamValues): boolean {
  if (!p.show_when) return true;
  return Object.entries(p.show_when).every(([k, allowed]) => allowed.includes(values[k] ?? ""));
}

function FileField({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const [busy, setBusy] = useState(false);
  async function upload(file: File) {
    setBusy(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await fetch(withProject("/api/uploads"), { method: "POST", body: form });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error);
      onChange(body.path);
    } catch (e) {
      toast.error(`Upload failed: ${(e as Error).message}`);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="grid gap-1.5">
      <div className="flex gap-2">
        <Input value={value} onChange={(e) => onChange(e.target.value)} placeholder="a path on this machine, or upload" className="font-mono text-xs" />
        <label className="inline-flex shrink-0 cursor-pointer items-center gap-1.5 rounded-md border px-3 text-xs hover:bg-accent">
          {busy ? <Loader2 className="size-3.5 animate-spin" /> : <Upload className="size-3.5" />} Upload
          <input type="file" className="hidden" accept=".png,.jpg,.jpeg,.webp,.glb,.wav,.ogg" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
        </label>
      </div>
    </div>
  );
}

/** A form drawn from a pipeline's parameter list; fields appear only when their condition holds.
 *
 * `providerByStage` maps a stage id to the provider chosen for it (e.g. { source: "meshy" }).
 * A param scoped to a stage+provider only shows when that stage's chosen provider matches —
 * the same "only options the selected model supports" behavior Meshy's panel has. */
export function ParamForm({ params, values, onChange, providerByStage }: { params: ParamSpec[]; values: ParamValues; onChange: (v: ParamValues) => void; providerByStage?: Record<string, string> }) {
  const set = (name: string, value: string) => onChange({ ...values, [name]: value });
  const applicable = (p: ParamSpec) => {
    if (!visible(p, values)) return false;
    if (p.stage && providerByStage && p.provider != null && providerByStage[p.stage] !== undefined && providerByStage[p.stage] !== p.provider) return false;
    return true;
  };
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {params.filter(applicable).map((p) => (
        <div key={p.name} className={p.kind === "textarea" || p.kind === "file" || p.name === "source" ? "grid gap-1.5 sm:col-span-2" : "grid gap-1.5"}>
          <Label htmlFor={`p-${p.name}`}>{p.label}{p.required && " *"}</Label>
          {p.kind === "choice" && p.choices ? (
            <Select value={values[p.name] ?? ""} onValueChange={(v) => set(p.name, v)}>
              <SelectTrigger id={`p-${p.name}`} className="w-full"><SelectValue /></SelectTrigger>
              <SelectContent>{p.choices.map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}</SelectContent>
            </Select>
          ) : p.kind === "textarea" ? (
            <Textarea id={`p-${p.name}`} value={values[p.name] ?? ""} onChange={(e) => set(p.name, e.target.value)} rows={6} className="font-mono text-xs" />
          ) : p.kind === "file" ? (
            <FileField value={values[p.name] ?? ""} onChange={(v) => set(p.name, v)} />
          ) : p.kind === "bool" ? (
            <Switch id={`p-${p.name}`} checked={values[p.name] === "true"} onCheckedChange={(on) => set(p.name, on ? "true" : "false")} />
          ) : (
            <Input id={`p-${p.name}`} type={p.kind === "number" ? "number" : "text"} step="any" value={values[p.name] ?? ""} onChange={(e) => set(p.name, e.target.value)} />
          )}
          {p.help && <p className="text-xs text-muted-foreground">{p.help}</p>}
        </div>
      ))}
    </div>
  );
}
