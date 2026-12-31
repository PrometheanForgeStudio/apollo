/** URL helpers that respect the configured base path. */

/** The base path this template is served under, e.g. `"/admin"`, or `""` at root. */
export function basePath(): string {
  if (typeof window === "undefined") return ""
  return (window as unknown as { TEMPLATE_BASE_PATH?: string }).TEMPLATE_BASE_PATH ?? ""
}

/** Join a base path with a path that starts with "/", normalizing slashes. */
export function withBasePath(path: string): string {
  const bp = basePath()
  if (!bp) return path
  return (bp.replace(/\/+$/, "") + path).replace(/\/+/g, "/")
}

/** Build a full URL under the current origin, including the base path. */
export function originUrl(path: string): string {
  if (typeof window === "undefined") return withBasePath(path)
  return `${window.location.origin}${withBasePath(path)}`
}
