import { ExternalLink, Maximize2 } from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { Integration } from "@/lib/server/integrations";
import { cn } from "@/lib/utils";

const STATE: Record<Integration["state"], string> = {
  running: "bg-emerald-500/15 text-emerald-300",
  installed: "bg-secondary text-secondary-foreground",
  missing: "bg-destructive/15 text-red-300",
};

export function IntegrationCard({ tool, compact = false }: { tool: Integration; compact?: boolean }) {
  return (
    <Card className="gap-3">
      <CardHeader>
        <div className="flex items-center gap-2">
          <span className={cn("size-2 rounded-full", tool.state === "running" ? "bg-emerald-400" : tool.state === "installed" ? "bg-stone-500" : "bg-red-400")} />
          <CardTitle className="text-sm">{tool.name}</CardTitle>
          <Badge className={cn("ml-auto", STATE[tool.state])}>{tool.state}</Badge>
        </div>
        <CardDescription>{tool.role}</CardDescription>
      </CardHeader>
      {!compact && (
        <CardContent className="grid gap-2 text-xs">
          <p className="text-muted-foreground">{tool.detail}</p>
          {tool.agentAccess && <p><span className="text-muted-foreground">Agents use it through </span>{tool.agentAccess}</p>}
          {tool.state !== "running" && tool.start && <p className="text-muted-foreground">Start: <code className="font-mono">{tool.start}</code></p>}
          {tool.url && (
            <div className="flex gap-2 pt-1">
              <Button size="sm" variant="outline" asChild>
                <Link href={`/connected?open=${tool.id}`}><Maximize2 /> Open here</Link>
              </Button>
              <Button size="sm" variant="ghost" asChild>
                <a href={tool.url} target="_blank" rel="noreferrer"><ExternalLink /> New tab</a>
              </Button>
            </div>
          )}
        </CardContent>
      )}
    </Card>
  );
}
