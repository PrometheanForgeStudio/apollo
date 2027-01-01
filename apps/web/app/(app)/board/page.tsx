"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Board } from "@workspace/studio-web/board/board"

import { prepareTask } from "@/components/studio/start-task"

function TaskBoard() {
  const { t } = useTranslation("studio")
  return (
    <Board
      start={(task, brief, folder) =>
        prepareTask(t, task, brief, folder, true)
      }
      reviewHref={(build) => `/build/?id=${build}`}
    />
  )
}

export default function BoardPage() {
  return (
    <React.Suspense>
      <TaskBoard />
    </React.Suspense>
  )
}
