"use client"

import * as React from "react"

import { Board } from "@/components/studio/board"

export default function BoardPage() {
  return (
    <React.Suspense>
      <Board />
    </React.Suspense>
  )
}
