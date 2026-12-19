"use client";

import { useEffect, useState } from "react";
import { Folder, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { Project } from "@/lib/projects";
import { Input } from "@/components/ui/input";

export function ProjectSelector() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [newName, setNewName] = useState("");
  const [newRoot, setNewRoot] = useState("");

  useEffect(() => {
    fetch("/api/projects", { cache: "no-store" })
      .then((r) => r.json())
      .then((data: Project[]) => {
        const list = data ?? [];
        setProjects(list);
        if (!selected && list[0]) setSelected(list[0].name);
      });
  }, [selected]);

  async function createProject() {
    if (!/^[a-z0-9][a-z0-9_-]*$/.test(newName)) return;
    setCreating(true);
    try {
      const res = await fetch("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: newName, repoRoot: newRoot }),
      });
      if (!res.ok) throw new Error((await res.json()).error);
      const project = await res.json();
      setProjects([...projects, project]);
      setSelected(project.name);
    } catch (error) {
      alert((error as Error).message);
    } finally {
      setCreating(false);
      setNewName("");
      setNewRoot("");
    }
  }

  const value = selected ?? projects[0]?.name ?? "default";

  return (
    <div className="flex items-center gap-2 border border-input bg-input px-3 py-1.5 rounded-md text-sm">
      <Folder className="size-3.5 shrink-0 text-muted-foreground" />
      <Select value={value} onValueChange={setSelected}>
        <SelectTrigger className="w-40 shrink-0 border-none bg-transparent px-0 py-0 text-sm">
          <SelectValue placeholder="Project" />
        </SelectTrigger>
        <SelectContent>
          {projects.map((p) => (
            <SelectItem key={p.name} value={p.name}>
              {p.name}
              <span className="ml-auto text-[10px] text-muted-foreground">{p.repoRoot}</span>
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {creating ? (
        <div className="flex items-center gap-2 min-w-0">
          <Input
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="project name"
            className="h-7 text-xs w-24 border-none focus:ring-0"
          />
          <Input
            value={newRoot}
            onChange={(e) => setNewRoot(e.target.value)}
            placeholder="repo root"
            className="h-7 text-xs flex-1 border-none focus:ring-0"
          />
          <Button size="sm" onClick={createProject} disabled={!newName || !newRoot}>
            Create
          </Button>
        </div>
      ) : (
        <Button size="sm" variant="outline" onClick={() => setCreating(true)}>
          <Plus className="size-3 shrink-0" />
        </Button>
      )}
    </div>
  );
}
