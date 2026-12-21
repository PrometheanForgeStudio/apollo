import { afterAll, describe, expect, it } from "vitest";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { validateRepoRoot } from "@/lib/setup";

describe("validateRepoRoot", () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "apollo-setup-"));
  const validDir = path.join(tmp, "repo");
  fs.mkdirSync(validDir, { recursive: true });
  const aFile = path.join(tmp, "a-file.txt");
  fs.writeFileSync(aFile, "x");

  afterAll(() => fs.rmSync(tmp, { recursive: true, force: true }));

  it("accepts an existing directory and resolves it", () => {
    const r = validateRepoRoot(validDir);
    expect(r.ok).toBe(true);
    expect(r.resolved).toBe(path.resolve(validDir));
    expect(r.error).toBeUndefined();
  });

  it("expands a leading ~ into the home folder (even when it does not exist)", () => {
    const r = validateRepoRoot("~/repo");
    expect(r.ok).toBe(false);
    expect(r.error).toContain(path.join(os.homedir(), "repo"));
  });

  it("rejects an empty path", () => {
    const r = validateRepoRoot("");
    expect(r.ok).toBe(false);
    expect(r.error).toBe("repoRoot required");
  });

  it("rejects whitespace-only path", () => {
    const r = validateRepoRoot("   ");
    expect(r.ok).toBe(false);
    expect(r.error).toBe("repoRoot required");
  });

  it("rejects a missing directory", () => {
    const missing = path.join(tmp, "does-not-exist");
    const r = validateRepoRoot(missing);
    expect(r.ok).toBe(false);
    expect(r.error).toContain("no such directory");
  });

  it("rejects a file instead of a directory", () => {
    const r = validateRepoRoot(aFile);
    expect(r.ok).toBe(false);
    expect(r.error).toContain("is not a directory");
  });
});
