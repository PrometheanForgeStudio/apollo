import { describe, expect, it, beforeEach, afterEach, vi } from "vitest";

vi.mock("server-only", () => ({}));

import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { resolveReadable } from "@/lib/server/paths";

const origRoot = process.env.STUDIO_REPO_ROOT;
let tmpRoot: string;
let srcAssetsRoot: string;
let createdSrcAssets = false;

beforeEach(() => {
  tmpRoot = fs.mkdtempSync(path.join(os.tmpdir(), "apollo-sec-XXXXXX"));
  process.env.STUDIO_REPO_ROOT = tmpRoot;
  // sourceAssetsDir resolves via tools/config/project.json → ~/apollo/source-assets;
  // create it so the bare-root case is deterministic on any machine. Never remove a
  // folder that already existed (it may hold real data on the user's machine).
  srcAssetsRoot = path.join(os.homedir(), "apollo", "source-assets");
  createdSrcAssets = !fs.existsSync(srcAssetsRoot);
  if (createdSrcAssets) fs.mkdirSync(srcAssetsRoot, { recursive: true });
});

afterEach(() => {
  fs.rmSync(tmpRoot, { recursive: true, force: true });
  if (createdSrcAssets) fs.rmSync(srcAssetsRoot, { recursive: true, force: true });
  process.env.STUDIO_REPO_ROOT = origRoot ?? "";
});

describe("resolveReadable (path confinement)", () => {
  it("rejects null, empty and NUL", () => {
    expect(resolveReadable("default", "")).toBeNull();
    expect(resolveReadable("default", "\0")).toBeNull();
  });

  it("rejects path traversal with ..", () => {
    expect(resolveReadable("default", "../..")).toBeNull();
    expect(resolveReadable("default", "docs/../../etc/passwd")).toBeNull();
    expect(resolveReadable("default", "..%2f..%2fetc")).toBeNull();
  });

  it("rejects absolute paths", () => {
    expect(resolveReadable("default", "/etc/passwd")).toBeNull();
    expect(resolveReadable("default", "/tmp/x")).toBeNull();
  });

  it("allows files under docs", () => {
    expect(resolveReadable("default", "docs/ARCHITECTURE.md")).toContain("docs/ARCHITECTURE.md");
  });

  it("allows files under tools/manifests", () => {
    expect(resolveReadable("default", "tools/manifests/x.json")).toContain("tools/manifests/x.json");
  });

  it("allows files under unreal/game/Saved/Screenshots", () => {
    expect(resolveReadable("default", "unreal/game/Saved/Screenshots/a.png")).toContain("Screenshots");
  });

  it("allows source-assets (absolute root outside repo)", () => {
    const out = resolveReadable("default", "source-assets/library/x.glb");
    expect(out).toContain("source-assets/library/x.glb");
    expect(out).not.toBeNull();
  });
  it("allows reading the bare source-assets root folder", () => {
    const out = resolveReadable("default", "source-assets");
    expect(out).toBe(path.resolve(os.homedir(), "apollo", "source-assets"));
  });

  it("rejects source-assets path traversal", () => {
    expect(resolveReadable("default", "source-assets/../../etc/passwd")).toBeNull();
  });

  it("rejects files outside every allowed root", () => {
    expect(resolveReadable("default", "secret.txt")).toBeNull();
    expect(resolveReadable("default", "node_modules/x.js")).toBeNull();
  });
});
