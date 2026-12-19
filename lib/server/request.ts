import "server-only";

/** The ?project= of a request, or "default" when absent or malformed. */
export function projectOf(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export const ASSET_ID = /^[a-z0-9][a-z0-9-]{0,63}$/;
export const VERSION = /^v\d{4,}$/;
export const PARAM_NAME = /^[a-z][a-z0-9_.]{0,63}$/;

export function fail(error: unknown, status = 400): Response {
  return Response.json({ error: error instanceof Error ? error.message : String(error) }, { status });
}
