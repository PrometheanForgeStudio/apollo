"use client"

import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Line,
  LineChart,
  XAxis,
  YAxis,
} from "recharts"

import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@workspace/ui/components/chart"

// Checked for colour-blind readers in this order, so series take them in turn.
const COLOURS = [
  { light: "#257de0", dark: "#338ced" },
  { light: "#f47230", dark: "#e76624" },
  { light: "#00b894", dark: "#00a888" },
  { light: "#f2a600", dark: "#d28e05" },
]
export const MAX_SERIES = COLOURS.length

export type ChartData = {
  /** The series' names; one series has an empty name. */
  series: string[]
  /** `values` holds one number per series, or null for a gap. */
  points: { label: string; values: (number | null)[] }[]
}

/** Bars or lines. Values are written on the marks, so colour is never the only clue. */
export default function AgentChart({
  kind,
  data,
}: {
  kind: "bars" | "line"
  data: ChartData
}) {
  const { series, points } = data
  const several = series.length > 1
  const config: ChartConfig = Object.fromEntries(
    series.map((name, i) => [`s${i}`, { label: name, theme: COLOURS[i] }])
  )
  const rows = points.map((p) => ({
    label: p.label,
    ...Object.fromEntries(p.values.map((v, i) => [`s${i}`, v])),
  }))
  const legend = several && <ChartLegend content={<ChartLegendContent />} />

  if (kind === "line")
    return (
      <ChartContainer config={config} className="aspect-auto h-56 w-full">
        <LineChart data={rows} margin={{ top: 20, right: 24 }}>
          <CartesianGrid vertical={false} />
          <XAxis dataKey="label" tickLine={false} axisLine={false} />
          <YAxis width="auto" tickLine={false} axisLine={false} />
          <ChartTooltip content={<ChartTooltipContent indicator="line" />} />
          {legend}
          {series.map((_, i) => (
            <Line
              key={i}
              dataKey={`s${i}`}
              stroke={`var(--color-s${i})`}
              strokeWidth={2}
              dot={{ r: 4, fill: `var(--color-s${i})` }}
              isAnimationActive={false}
            >
              {/* Only where each line ends: a number on every point goes unread. */}
              <LabelList
                dataKey={`s${i}`}
                content={({ x, y, value, index }) =>
                  index === rows.length - 1 && value != null ? (
                    <text
                      x={Number(x)}
                      y={Number(y) - 10}
                      textAnchor="middle"
                      className="fill-foreground tabular-nums"
                    >
                      {String(value)}
                    </text>
                  ) : null
                }
              />
            </Line>
          ))}
        </LineChart>
      </ChartContainer>
    )

  const height = points.length * (series.length * 18 + 14) + (several ? 40 : 8)
  return (
    <ChartContainer
      config={config}
      className="aspect-auto w-full"
      style={{ height }}
    >
      <BarChart data={rows} layout="vertical" margin={{ right: 56 }} barGap={2}>
        <XAxis type="number" hide />
        <YAxis
          type="category"
          dataKey="label"
          width="auto"
          tickLine={false}
          axisLine={false}
        />
        <ChartTooltip content={<ChartTooltipContent />} />
        {legend}
        {series.map((_, i) => (
          <Bar
            key={i}
            dataKey={`s${i}`}
            fill={`var(--color-s${i})`}
            barSize={16}
            radius={[0, 4, 4, 0]}
            isAnimationActive={false}
          >
            <LabelList
              dataKey={`s${i}`}
              position="right"
              className="fill-foreground tabular-nums"
            />
          </Bar>
        ))}
      </BarChart>
    </ChartContainer>
  )
}
