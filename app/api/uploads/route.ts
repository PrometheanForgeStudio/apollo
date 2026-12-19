import { fail, projectOf } from "@/lib/server/request";
import { saveUpload, UPLOAD_LIMIT } from "@/lib/server/studio";

/** Save one source file (a reference picture, a GLB to import) and return where it went. */
export async function POST(request: Request) {
  const size = Number(request.headers.get("content-length") ?? 0);
  if (size > UPLOAD_LIMIT + 1024 * 1024) return fail("file is larger than 512 MB", 413);
  const form = await request.formData();
  const file = form.get("file");
  if (!(file instanceof File)) return fail("send the file as form field 'file'");
  try {
    return Response.json({ path: await saveUpload(projectOf(request), file.name, await file.arrayBuffer()) });
  } catch (e) {
    return fail(e);
  }
}
