"use client"

import { useTranslation } from "react-i18next"
import { versionUrl } from "@workspace/studio-web/api"
import type { VersionRecord } from "@/lib/studio/types"
import type { Box } from "./model"
import type { PartsEditor } from "./use-parts-editor"

/** The whole picture, with the parts drawn or boxed on it. */
export function PartsPicture({
  asset,
  record,
  path,
  editor,
}: {
  asset: string
  record: VersionRecord
  path: string
  editor: PartsEditor
}) {
  const { t } = useTranslation("studio")
  const { parts, picked, box, size, setSize, from, down, drag } = editor
  const [W, H] = size
  const dot = Math.max(W, H) / 140
  const rect = (b: Box) => ({
    x: b[0] * W,
    y: b[1] * H,
    width: (b[2] - b[0]) * W,
    height: (b[3] - b[1]) * H,
  })
  const anyDrawn = parts.some((p) => p.drawn)

  return (
    <div className="checker relative mx-auto w-fit">
      {/* eslint-disable-next-line @next/next/no-img-element -- a version's own file, shown as it is */}
      <img
        src={versionUrl(asset, record.version, path)}
        alt={t("animationParts.wholePicture")}
        onLoad={(e) =>
          setSize([e.currentTarget.naturalWidth, e.currentTarget.naturalHeight])
        }
        className={`block max-h-[55vh] ${anyDrawn ? "opacity-25" : ""}`}
      />
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="absolute inset-0 size-full cursor-crosshair touch-none"
        onPointerDown={down}
        onPointerMove={drag}
        onPointerUp={() => (from.current = null)}
        onPointerCancel={() => (from.current = null)}
      >
        {parts.map((p) => {
          if (!p.drawn || !p.place) return null
          const long = p.place.size * Math.max(W, H)
          const width =
            (p.drawn.width * long) / Math.max(p.drawn.width, p.drawn.height)
          const height =
            (p.drawn.height * long) / Math.max(p.drawn.width, p.drawn.height)
          const cx = p.place.cx * W
          const cy = p.place.cy * H
          return (
            <image
              key={p.name}
              href={versionUrl(asset, record.version, p.drawn.path)}
              x={cx - width / 2}
              y={cy - height / 2}
              width={width}
              height={height}
              transform={`rotate(${-p.place.angle} ${cx} ${cy})`}
              opacity={p.again ? 0.3 : 1}
            />
          )
        })}
        {parts.map((p) => (
          <g key={p.name}>
            {!p.drawn ? (
              <rect
                {...rect(p.box)}
                fill="rgba(59,130,246,0.12)"
                stroke="#3b82f6"
                strokeWidth={dot / 2}
              />
            ) : null}
            {!p.drawn ? (
              <text
                x={p.box[0] * W + dot}
                y={p.box[1] * H + dot * 4}
                fontSize={dot * 3.5}
                fill="#1d4ed8"
              >
                {p.name}
              </text>
            ) : null}
            {p.pivot && p.name === picked ? (
              <circle
                cx={p.pivot[0] * W}
                cy={p.pivot[1] * H}
                r={dot}
                fill="#f59e0b"
                stroke="#000"
                strokeWidth={dot / 4}
              />
            ) : null}
          </g>
        ))}
        {box ? (
          <rect
            {...rect(box)}
            fill="none"
            stroke="#22c55e"
            strokeWidth={dot / 2}
            strokeDasharray={`${dot * 2} ${dot}`}
          />
        ) : null}
      </svg>
    </div>
  )
}
