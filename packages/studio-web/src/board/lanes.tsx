"use client"

import {
  DndContext,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core"
import type { Task } from "@workspace/studio-web/types/tasks"
import { COLUMNS, columnOf, rank, under } from "@workspace/studio-web/board/columns"
import { Lane } from "@workspace/studio-web/board/lane"
import { TaskCard } from "@workspace/studio-web/board/task-card"

export function Lanes({
  tasks,
  shown,
  titled,
  drop,
  open,
  stop,
}: {
  tasks: Task[]
  /** Those the filters let through. */
  shown: Task[]
  titled: (name?: string) => string | undefined
  drop: (event: DragEndEvent) => void
  open: (id: string) => void
  stop: (task: Task) => Promise<void>
}) {
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor)
  )
  return (
    <DndContext
      id="board"
      sensors={sensors}
      collisionDetection={under}
      onDragEnd={drop}
    >
      <div className="flex min-h-[60vh] items-stretch gap-3 overflow-x-auto pb-2">
        {COLUMNS.map((column) => {
          const here = shown
            .filter((x) => columnOf(x) === column)
            .sort((a, b) => rank(b) - rank(a))
          return (
            <Lane key={column} column={column} count={here.length}>
              {here.map((task) => (
                <TaskCard
                  key={task.id}
                  task={task}
                  role={titled(task.role)}
                  waitsFor={tasks
                    .filter((x) => task.waits_for.includes(x.id))
                    .map((x) => x.title)
                    .join(", ")}
                  open={() => open(task.id)}
                  stop={() => void stop(task)}
                />
              ))}
            </Lane>
          )
        })}
      </div>
    </DndContext>
  )
}
