import { currentLocale } from "@/lib/i18n"
import type { Note, VersionRecord } from "@/lib/studio/types"
import { parseServerTime } from "@workspace/app-shell/lib/time"

export const when = (time: string) =>
  parseServerTime(time).toLocaleString(currentLocale())

export const mainGlb = (v: VersionRecord | undefined) => {
  const main = v?.main_artifact ? v.artifacts[v.main_artifact] : undefined
  return main?.kind === "mesh.glb" ? main : undefined
}

/** A stored camera as the angles the viewer turns by. */
export function spherical(camera: NonNullable<Note["camera"]>) {
  const [x, y, z] = camera.position.map((v, i) => v - camera.target[i]!) as [
    number,
    number,
    number,
  ]
  const length = Math.hypot(x, y, z) || 1
  return {
    azimuth: (Math.atan2(x, z) * 180) / Math.PI,
    elevation: (Math.asin(y / length) * 180) / Math.PI,
  }
}
