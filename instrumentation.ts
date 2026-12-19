/** Start the job scheduler (heavy-job queue and follow-up steps) when the server starts. */
export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") {
    const { ensureScheduler } = await import("./lib/server/scheduler");
    ensureScheduler();
  }
}
