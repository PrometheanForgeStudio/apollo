/** The remote login cookie: a hash of STUDIO_TOKEN, never the token itself. */
export const COOKIE = "studio_session";

async function sha256(text: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}

export async function sessionValue(): Promise<string> {
  return sha256(`apollo:${process.env.STUDIO_TOKEN ?? ""}`);
}
