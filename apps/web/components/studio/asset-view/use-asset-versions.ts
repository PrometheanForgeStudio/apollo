import * as React from "react"
import { useSearchParams } from "next/navigation"

import type { Comparison } from "@workspace/viewer/glb-view"
import { useStudio } from "@workspace/studio-web/api"
import type { AssetDetail, VersionRecord } from "@/lib/studio/types"

/** The asset, the version on screen, the one it is compared with and the run being followed. */
export function useAssetVersions(id: string) {
  const search = useSearchParams()
  const [run, setRun] = React.useState(search.get("run"))
  const [picked, setPicked] = React.useState(search.get("v"))
  // A link to another version of this asset (from an agent, say) has to switch to it.
  const wanted = search.get("v")
  const [asked, setAsked] = React.useState(wanted)
  if (wanted !== asked) {
    setAsked(wanted)
    setPicked(wanted)
  }
  const {
    data: asset,
    error,
    reload,
  } = useStudio<AssetDetail>(`/assets/${id}`, 4000)
  const version = picked ?? asset?.latest ?? ""
  const [against, setAgainst] = React.useState("")
  const [mode, setMode] = React.useState<Comparison["mode"]>("slider")
  const running = asset?.versions_detail.some((v) => v.status === "running")
  const { data: rec, reload: reloadVersion } = useStudio<VersionRecord>(
    version ? `/assets/${id}/versions/${version}` : null,
    running || run ? 2000 : 10000
  )
  const { data: otherRec } = useStudio<VersionRecord>(
    against && against !== version ? `/assets/${id}/versions/${against}` : null
  )
  return {
    run,
    setRun,
    setPicked,
    asset,
    error,
    reload,
    version,
    against,
    setAgainst,
    mode,
    setMode,
    running,
    rec,
    reloadVersion,
    otherRec,
  }
}
