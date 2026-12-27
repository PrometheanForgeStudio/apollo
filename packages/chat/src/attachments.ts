/** What can be attached to a message: pictures, and text files to be read. */

export type Picture = { media_type: string; data: string }
export type TextFile = { name: string; text: string }

export const MOST = 4
export const TYPES = ["image/png", "image/jpeg", "image/webp", "image/gif"]
const BYTES = 5 * 1024 * 1024

/** A picture, or a text file to be read. */
export type Attached =
  | (Picture & { name: string; text?: never })
  | (TextFile & { data?: never; media_type?: never })

const TEXT = /\.(txt|md|json|py|csv|ya?ml|ini|log|sh|js|ts|gd|cs|cpp|h)$/i
const CHARS = 100_000

export const extras = (attached: Attached[]) => ({
  pictures: attached.flatMap((a) =>
    a.data !== undefined ? [{ media_type: a.media_type, data: a.data }] : []
  ),
  files: attached.flatMap((a) =>
    a.text !== undefined ? [{ name: a.name, text: a.text }] : []
  ),
})

export const dataUrl = (p: Picture) => `data:${p.media_type};base64,${p.data}`

export const fits = (file: File) =>
  TYPES.includes(file.type)
    ? file.size <= BYTES
    : TEXT.test(file.name) && file.size <= CHARS

export function read(file: File): Promise<Attached> {
  if (!TYPES.includes(file.type))
    return file.text().then((text) => ({
      // The server takes no colon in a name.
      name: file.name.replaceAll(":", "-"),
      text,
    }))
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () =>
      resolve({
        name: file.name,
        media_type: file.type,
        data: String(reader.result).split(",")[1] ?? "",
      })
    reader.onerror = () => reject(reader.error)
    reader.readAsDataURL(file)
  })
}
