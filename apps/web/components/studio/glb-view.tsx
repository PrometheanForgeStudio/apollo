"use client"

import { useEffect, useRef, useState } from "react"
import * as THREE from "three"
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js"
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js"
import { PauseIcon, PlayIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import { cn } from "@workspace/ui/lib/utils"

import {
  PLAIN,
  VIEWS,
  frame,
  loadModel,
  type Loaded,
  type Look,
  type Shading,
  type View,
} from "@/lib/studio/three-view"
import "./studio.css"

export type Comparison = {
  src: string
  /** What each side is called. */
  labels: [string, string]
  mode: "slider" | "side"
}

const SHADINGS: [Shading, string][] = [
  ["lit", "Lit"],
  ["unlit", "Unlit"],
  ["clay", "Clay"],
  ["normals", "Normals"],
  ["uv", "UV"],
]
const TOGGLES = [
  ["wire", "Wire"],
  ["grid", "Grid"],
  ["size", "Size"],
  ["bones", "Bones"],
] as const

function bonesOf(root: THREE.Object3D) {
  root.updateMatrixWorld(true)
  const bones: { name: string; point: [number, number, number] }[] = []
  root.traverse((o) => {
    if (!(o as THREE.Bone).isBone) return
    const at = o.getWorldPosition(new THREE.Vector3())
    // userData.name is the name in the file; three.js rewrites its own copy.
    const name = (o.userData.name as string) || o.name
    bones.push({ name, point: [at.x, at.y, at.z] })
  })
  return bones
}

const metres = (v: number) => `${v.toFixed(v < 10 ? 2 : 1)} m`

/**
 * A GLB you can turn and zoom, on plain three.js (no React renderer). With `tools` it also offers
 * ways of shading, sizes, bones and set views. With `compare` a second model shares the camera.
 * Frees the GPU context on unmount.
 */
export function GlbView({
  src,
  className,
  onPick,
  marks,
  onBones,
  tools = false,
  compare,
}: {
  src: string
  className?: string
  /** A click (not a drag) on the model, in the model's own coordinates, with a picture of the view
   * that marks the spot (a PNG data URL). */
  onPick?: (point: [number, number, number], shot: string) => void
  /** Spheres to show on the model; `size` is their radius as a share of its height. `through` shows
   * one that sits inside the model, such as a joint. */
  marks?: {
    point: [number, number, number]
    size: number
    through?: boolean
  }[]
  /** The model's joints and where they are at rest, once it has loaded. */
  onBones?: (bones: { name: string; point: [number, number, number] }[]) => void
  tools?: boolean
  compare?: Comparison
}) {
  const host = useRef<HTMLDivElement>(null)
  // Told apart by address, so a new model reads as loading without an effect resetting it.
  const [loaded, setLoaded] = useState<{
    src: string
    error?: string
    clips: string[]
    finishes: string[]
    triangles: number
    size: [number, number, number]
    skinned: boolean
  }>()
  const [look, setLook] = useState<Look>(PLAIN)
  const [clip, setClip] = useState(0)
  const [playing, setPlaying] = useState(true)
  const [split, setSplit] = useState(50)

  // What the render loop reads: changing any of it never loads the model again.
  const live = useRef({
    look,
    clip,
    playing,
    split,
    compare,
    onPick,
    marks,
    onBones,
  })
  const api = useRef<{ refresh: () => void; view: (v: View) => void }>(null)
  useEffect(() => {
    live.current = {
      look,
      clip,
      playing,
      split,
      compare,
      onPick,
      marks,
      onBones,
    }
    api.current?.refresh()
  }, [look, clip, playing, split, compare, onPick, marks, onBones])

  const other = compare?.src
  useEffect(() => {
    const el = host.current
    if (!el) return
    let disposed = false
    let frameId = 0
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    el.prepend(renderer.domElement)

    const pmrem = new THREE.PMREMGenerator(renderer)
    const environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture
    const camera = new THREE.PerspectiveCamera(40, 1, 0.01, 1000)
    const controls = new OrbitControls(camera, renderer.domElement)
    controls.enableDamping = true
    const models: Loaded[] = []
    const clock = new THREE.Clock()

    const dots = new THREE.Group()
    const dot = new THREE.SphereGeometry(1, 16, 12)
    const red = new THREE.MeshBasicMaterial({
      color: 0xff3b30,
      transparent: true,
      opacity: 0.45,
      depthWrite: false,
    })
    const inside = red.clone()
    inside.depthTest = false
    inside.opacity = 0.8

    let width = 1
    let height = 1
    const resize = () => {
      width = el.clientWidth || 1
      height = el.clientHeight || 1
      renderer.setSize(width, height, false)
      renderer.domElement.style.width = "100%"
      renderer.domElement.style.height = "100%"
    }
    const observer = new ResizeObserver(resize)
    observer.observe(el)
    resize()

    const draw = (model: Loaded, x: number, w: number, from = 0, to = w) => {
      camera.aspect = w / height
      // Half the width holds less: draw smaller rather than cut the sides off.
      camera.zoom =
        live.current.compare?.mode === "side" ? Math.min(1, w / height) : 1
      camera.updateProjectionMatrix()
      renderer.setViewport(x, 0, w, height)
      renderer.setScissor(x + from, 0, to - from, height)
      renderer.render(model.scene, camera)
    }
    const paint = () => {
      const [first, second] = models
      if (!first) return
      renderer.setScissorTest(true)
      if (!second) draw(first, 0, width)
      else if (live.current.compare?.mode === "side") {
        draw(second, 0, width / 2)
        draw(first, width / 2, width / 2)
      } else {
        // One picture, the other version left of the divider.
        const at = (width * live.current.split) / 100
        draw(second, 0, width, 0, at)
        draw(first, 0, width, at, width)
      }
    }
    const loop = () => {
      if (disposed) return
      frameId = requestAnimationFrame(loop)
      const dt = clock.getDelta()
      if (live.current.playing) for (const m of models) m.mixer.update(dt)
      controls.update()
      paint()
    }
    // The canvas is only readable in the same task that drew it, so draw and copy together.
    const shoot = (at: THREE.Vector3, model: Loaded) => {
      const mark = new THREE.Mesh(dot, inside)
      mark.position.copy(at)
      mark.scale.setScalar(0.02 * (model.size.y || 1))
      model.scene.add(mark)
      paint()
      const from = renderer.domElement
      const out = document.createElement("canvas")
      out.width = Math.min(from.width, 1024)
      out.height = Math.round((from.height * out.width) / from.width)
      out.getContext("2d")!.drawImage(from, 0, 0, out.width, out.height)
      model.scene.remove(mark)
      return out.toDataURL("image/png")
    }

    let playingClip = -1
    let applied: Look | undefined
    const refresh = () => {
      const now = live.current
      for (const model of models) {
        // Only when it changes: applying makes new materials.
        if (now.look !== applied) model.apply(now.look)
        if (now.clip !== playingClip && model.clips.length) {
          model.mixer.stopAllAction()
          const next = model.clips[now.clip] ?? model.clips[0]!
          model.mixer.clipAction(next).play()
        }
      }
      playingClip = now.clip
      applied = now.look
      dots.clear()
      for (const mark of now.marks ?? []) {
        const sphere = new THREE.Mesh(dot, mark.through ? inside : red)
        sphere.position.set(...mark.point)
        sphere.scale.setScalar(mark.size * (models[0]?.size.y || 1))
        dots.add(sphere)
      }
    }

    let down: [number, number] | null = null
    const onDown = (e: PointerEvent) => {
      down = [e.clientX, e.clientY]
    }
    const onUp = (e: PointerEvent) => {
      const from = down
      down = null
      const model = models[0]
      if (!live.current.onPick || !model || !from) return
      if (Math.hypot(e.clientX - from[0], e.clientY - from[1]) > 4) return // that was a turn
      const box = renderer.domElement.getBoundingClientRect()
      const ray = new THREE.Raycaster()
      ray.setFromCamera(
        new THREE.Vector2(
          ((e.clientX - box.left) / box.width) * 2 - 1,
          -((e.clientY - box.top) / box.height) * 2 + 1
        ),
        camera
      )
      const hit = ray.intersectObject(model.root, true)[0]
      if (hit)
        live.current.onPick(
          [hit.point.x, hit.point.y, hit.point.z],
          shoot(hit.point, model)
        )
    }
    renderer.domElement.addEventListener("pointerdown", onDown)
    renderer.domElement.addEventListener("pointerup", onUp)

    const urls = other ? [src, other] : [src]
    Promise.all(urls.map((url) => loadModel(url, environment)))
      .then((found) => {
        if (disposed) return found.forEach((m) => m.dispose())
        models.push(...found)
        const first = found[0]!
        first.scene.add(dots)
        // Before any clip plays, so the joints are read at rest.
        live.current.onBones?.(bonesOf(first.root))
        frame(camera, controls.target, first.box, "angle")
        api.current = {
          refresh,
          view: (v) => frame(camera, controls.target, first.box, v),
        }
        refresh()
        setLoaded({
          src,
          clips: first.clips.map((a, i) => a.name || `Clip ${i + 1}`),
          triangles: first.triangles,
          size: first.size.toArray() as [number, number, number],
          skinned: first.skinned,
          finishes: first.finishes,
        })
        loop()
      })
      .catch((e: unknown) => {
        if (disposed) return
        const error = e instanceof Error ? e.message : String(e)
        setLoaded({
          src,
          error,
          clips: [],
          finishes: [],
          triangles: 0,
          size: [0, 0, 0],
          skinned: false,
        })
      })

    return () => {
      disposed = true
      api.current = null
      renderer.domElement.removeEventListener("pointerdown", onDown)
      renderer.domElement.removeEventListener("pointerup", onUp)
      cancelAnimationFrame(frameId)
      observer.disconnect()
      controls.dispose()
      for (const model of models) model.dispose()
      dot.dispose()
      red.dispose()
      inside.dispose()
      environment.dispose()
      pmrem.dispose()
      renderer.dispose()
      renderer.forceContextLoss()
      renderer.domElement.remove()
    }
  }, [src, other])

  const state = loaded?.src === src ? loaded : undefined
  const clips = state?.clips ?? []
  return (
    <div className="grid min-w-0 gap-2">
      {tools && (
        <div className="flex flex-wrap items-center gap-1">
          {SHADINGS.map(([value, label]) => (
            <Button
              key={value}
              size="xs"
              variant={look.shading === value ? "secondary" : "ghost"}
              aria-pressed={look.shading === value}
              onClick={() => setLook({ ...look, shading: value })}
            >
              {label}
            </Button>
          ))}
          <span className="mx-1 h-4 w-px bg-border" />
          {TOGGLES.map(([key, label]) =>
            key === "bones" && !state?.skinned ? null : (
              <Button
                key={key}
                size="xs"
                variant={look[key] ? "secondary" : "ghost"}
                aria-pressed={look[key]}
                onClick={() => setLook({ ...look, [key]: !look[key] })}
              >
                {label}
              </Button>
            )
          )}
          {state?.finishes.length ? (
            <select
              aria-label="Finish"
              value={look.finish}
              onChange={(e) => setLook({ ...look, finish: e.target.value })}
              className="rounded-md border bg-background px-2 py-0.5 text-xs"
            >
              <option value="">No finish</option>
              {state.finishes.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          ) : null}
          <span className="mx-1 h-4 w-px bg-border" />
          {(Object.keys(VIEWS) as View[]).map((v) => (
            <Button
              key={v}
              size="xs"
              variant="ghost"
              className="capitalize"
              onClick={() => api.current?.view(v)}
            >
              {v === "angle" ? "Frame" : v}
            </Button>
          ))}
        </div>
      )}
      <div
        ref={host}
        className={cn("checker relative overflow-hidden rounded-lg", className)}
      >
        {compare && (
          <>
            <span className="absolute top-2 left-2 rounded-md border bg-background px-2 py-0.5 text-xs">
              {compare.labels[1]}
            </span>
            <span className="absolute top-2 right-2 rounded-md border bg-background px-2 py-0.5 text-xs">
              {compare.labels[0]}
            </span>
          </>
        )}
        {compare?.mode === "slider" && (
          <>
            <span
              className="pointer-events-none absolute inset-y-0 w-px bg-primary"
              style={{ left: `${split}%` }}
            />
            <input
              type="range"
              min={0}
              max={100}
              value={split}
              onChange={(e) => setSplit(Number(e.target.value))}
              aria-label="Divider between the two versions"
              className="absolute inset-x-0 bottom-10 w-full accent-primary"
            />
          </>
        )}
        {state && !state.error && tools && (
          <p className="pointer-events-none absolute right-2 bottom-2 rounded-md border bg-background/80 px-2 py-0.5 font-mono text-xs">
            {state.triangles.toLocaleString()} triangles ·{" "}
            {state.size.map(metres).join(" × ")}
          </p>
        )}
        {clips.length > 0 && (
          <div className="absolute bottom-2 left-2 z-10 flex items-center gap-1">
            <Button
              size="icon-xs"
              variant="outline"
              aria-label={playing ? "Pause" : "Play"}
              onClick={() => setPlaying(!playing)}
            >
              {playing ? <PauseIcon /> : <PlayIcon />}
            </Button>
            {clips.length > 1 && (
              <select
                aria-label="Animation"
                value={clip}
                onChange={(e) => setClip(Number(e.target.value))}
                className="rounded-md border bg-background px-2 py-1 text-xs"
              >
                {clips.map((name, i) => (
                  <option key={i} value={i}>
                    {name}
                  </option>
                ))}
              </select>
            )}
          </div>
        )}
        {!state && (
          <div className="absolute inset-0 animate-pulse bg-muted/40" />
        )}
        {state?.error && (
          <p className="absolute inset-0 flex items-center justify-center p-4 text-center text-xs text-muted-foreground">
            Could not show this model: {state.error}
          </p>
        )}
      </div>
    </div>
  )
}
