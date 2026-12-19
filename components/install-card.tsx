"use client";

import { Download, TriangleAlert } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Switch } from "@/components/ui/switch";
import { usePoll } from "@/hooks/use-poll";
import { fileUrl } from "@/lib/files";
import type { ModelSummary } from "@/lib/types";

type Row = { id: string; description: string; licence: string; location: string; status: string };

const pascal = (name: string) =>
  name
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join("");

/**
 * Install an approved model into Unreal, then take a picture of it there. The install itself refuses
 * a file without a recorded approval; this card also warns when the asset register has no row for it.
 */
export function InstallCard({ model }: { model: ModelSummary }) {
  const router = useRouter();
  const { data: register } = usePoll<{ file: string; rows: Row[] }>(`/api/register?for=${model.name}`, 0);
  const [parts, setParts] = useState(false);
  const [hero, setHero] = useState(true);
  const [confirm, setConfirm] = useState(false);
  const character = model.type === "character" || model.type === "enemy";
  const asset = model.name.replace(/-/g, "_");
  const folder = `/Game/${character ? "Characters" : "Props"}/${pascal(asset)}`;
  const mesh = `${folder}/${character || parts ? "SK_" : "SM_"}${pascal(asset)}`;
  const file = model.approved ? `source-assets/models/${model.name}/${model.approved.file}` : null;
  const rows = register?.rows ?? [];

  async function install() {
    setConfirm(false);
    if (!file) return;
    const args = character
      ? ["asset", "character", "--model", file, "--name", asset]
      : ["asset", "prop", "--model", file, "--name", asset, ...(hero ? ["--hero"] : []), ...(parts ? ["--parts"] : []), ...(model.height ? ["--height", String(model.height)] : [])];
    const res = await fetch("/api/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ args, then: [{ type: "tool", args: ["content", "picture", mesh, "--name", asset] }] }),
    });
    const body = await res.json();
    if (!res.ok) return toast.error(body.error);
    router.push(`/jobs/${body.id}`);
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">Install into Unreal</CardTitle>
        <CardDescription>
          {model.approved ? `Approved ${model.approved.date}: ${model.approved.file}` : "Not approved yet: approve it in Kiln Studio and record it first."}
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3 text-xs">
        <div className="grid gap-1">
          <span className="font-medium text-muted-foreground">Asset register</span>
          {register && rows.length === 0 && (
            <p className="flex gap-1.5 text-amber-300">
              <TriangleAlert className="size-3.5 shrink-0" /> No row names source-assets/models/{model.name}/. Add one to {register.file} before installing.
            </p>
          )}
          {rows.map((r) => (
            <a key={r.id} href={fileUrl(register!.file)} target="_blank" rel="noreferrer" className="rounded border p-1.5 hover:border-primary/50">
              <span className="font-mono">{r.id}</span> · {r.status} · {r.licence || "licence?"}
              <span className="line-clamp-2 text-muted-foreground">{r.description}</span>
            </a>
          ))}
        </div>
        {!character && (
          <>
            <label className="flex items-center justify-between gap-2">
              Keep named parts movable (rotors, lids)
              <Switch checked={parts} onCheckedChange={setParts} />
            </label>
            <label className="flex items-center justify-between gap-2">
              Hero tier
              <Switch checked={hero} onCheckedChange={setHero} />
            </label>
          </>
        )}
        <p className="text-muted-foreground">
          Becomes <span className="font-mono">{mesh}</span>, then a picture is taken in Unreal. The Unreal editor must be closed.
        </p>
        <Button size="sm" disabled={!file} onClick={() => (rows.length ? install() : setConfirm(true))}>
          <Download /> Install
        </Button>
      </CardContent>
      <Dialog open={confirm} onOpenChange={setConfirm}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>No asset register row</DialogTitle>
            <DialogDescription>
              The rule is to record every asset in the register before it enters unreal/game/Content. Install anyway?
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirm(false)}>Not yet</Button>
            <Button variant="destructive" onClick={install}>Install anyway</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
