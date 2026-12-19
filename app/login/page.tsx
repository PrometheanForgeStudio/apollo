"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

function Login() {
  const next = useSearchParams().get("next") ?? "/";
  const [token, setToken] = useState("");
  const [error, setError] = useState("");
  return (
    <form
      className="mx-auto mt-24 grid w-full max-w-sm gap-3 p-4"
      onSubmit={async (e) => {
        e.preventDefault();
        const res = await fetch("/api/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token }) });
        if (res.ok) location.replace(next.startsWith("/") && !next.startsWith("//") ? next : "/");
        else setError((await res.json().catch(() => ({}))).error ?? "Could not log in");
      }}
    >
      <h1 className="text-lg font-semibold">Apollo</h1>
      <p className="text-sm text-muted-foreground">Type the STUDIO_TOKEN the Studio was started with.</p>
      <Input type="password" autoComplete="current-password" value={token} onChange={(e) => setToken(e.target.value)} />
      {error && <p className="text-sm text-red-300">{error}</p>}
      <Button type="submit" disabled={!token}>Log in</Button>
    </form>
  );
}

export default function LoginPage() {
  return (
    <Suspense>
      <Login />
    </Suspense>
  );
}
