"use client";

import { useEffect, useState } from "react";
import { Folder, Plus } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { Project } from "@/lib/projects";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export function ProjectSelector() {
  const router = useRouter();
  const params = useSearchParams();
  const pathname = usePathname();
  const current = params.get("project") ?? undefined;

  const [projects, setProjects] = useState<Project[]>([]);
  const [open, setOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newRoot, setNewRoot] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("/api/projects", { cache: "no-store" })
      .then((r) => r.json())
      .then((data: Project[]) => setProjects(data ?? []));
  }, []);

  /** Navigate to the same page with `?project=<name>` so every API call on every page
   *  runs in the selected project's context. Keeps all other search params intact. */
  function selectProject(name: string) {
    const next = new URLSearchParams(params);
    next.set("project", name);
    router.push(`${pathname}?${next.toString()}`, { scroll: false });
  }

  async function createProject() {
    setError("");
    if (!/^[a-z0-9][a-z0-9_-]*$/.test(newName)) { setError("bad project name"); return; }
    if (!newRoot.trim()) { setError("repo root required"); return; }
    try {
      const res = await fetch("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: newName, repoRoot: newRoot }),
      });
      if (!res.ok) throw new Error((await res.json()).error);
      const project = await res.json();
      setProjects([...projects, project]);
      setOpen(false);
      setNewName("");
      setNewRoot("");
      selectProject(project.name);
    } catch (error) {
      setError((error as Error).message);
    }
  }

  return (
    <>
      <div className="flex items-center gap-2 min-w-0 border border-input bg-input px-3 py-1.5 rounded-md text-sm">
        <Folder className="size-3.5 shrink-0 text-muted-foreground" />
        <Select value={current ?? "default"} onValueChange={selectProject}>
          <SelectTrigger className="w-full min-w-[10rem] text-sm">
            <SelectValue placeholder="Project" />
          </SelectTrigger>
          <SelectContent>
            {projects.map((p) => (
              <SelectItem key={p.name} value={p.name}>{p.name}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Button size="sm" variant="outline" onClick={() => setOpen(true)}>
          <Plus className="size-3 shrink-0" />
        </Button>
      </div>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:w-[420px]">
          <DialogHeader>
            <DialogTitle>New project</DialogTitle>
            <DialogDescription>A project keeps jobs, threads and decisions isolated in its own folder.</DialogDescription>
          </DialogHeader>
          <div className="grid gap-3 p-4">
            <div className="grid gap-1">
              <Label>Name</Label>
              <Input
                value={newName}
                onChange={(e) => { setNewName(e.target.value); setError(""); }}
                placeholder="my-game"
                className="h-7 text-xs border-none focus:ring-0"
              />
            </div>
            <div className="grid gap-1">
              <Label>Repository root</Label>
              <Input
                value={newRoot}
                onChange={(e) => { setNewRoot(e.target.value); setError(""); }}
                placeholder="~/Projects/my-game"
                className="h-7 text-xs border-none focus:ring-0"
              />
            </div>
            {error && <div className="rounded-md border border-destructive/50 bg-destructive/10 p-2 text-xs text-destructive">{error}</div>}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button
              onClick={createProject}
              disabled={!newName || !newRoot.trim()}
            >
              Create
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
