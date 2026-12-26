"use client"

import * as React from "react"
import { useRouter } from "next/navigation"

// The page moved to /tools/. A static export can't redirect on the server, so this forwards in the browser.
export default function ProvidersMoved() {
  const router = useRouter()
  React.useEffect(() => router.replace("/tools/"), [router])
  return null
}
