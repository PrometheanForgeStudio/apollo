import { studio } from "@workspace/studio-web/api"

export const MODEL_FILE = /\.(glb|gltf|fbx|obj|stl|blend)$/i
const SIDECAR = /\.(bin|mtl|png|jpe?g|webp)$/i

const put = async (file: File, group = "") => {
  const query = `name=${encodeURIComponent(file.name)}${group ? `&group=${group}` : ""}`
  const { path } = await studio<{ path: string }>(`/uploads?${query}`, {
    method: "PUT",
    file,
  })
  return path
}

/** Uploads one file, or a model with what it names beside it (a glTF's .bin and textures, an OBJ's
 * .mtl): those keep their names, in a folder of their own. Returns the model's path. */
export async function uploadModel(files: File[]): Promise<string> {
  const main = files.find((f) => MODEL_FILE.test(f.name)) ?? files[0]
  if (!main) throw new Error("No file to upload.")
  const beside = files.filter((f) => f !== main && SIDECAR.test(f.name))
  if (!beside.length) return put(main)
  const group = crypto.randomUUID()
  for (const file of beside) await put(file, group)
  return put(main, group)
}
