"use client"

import { useEffect, useRef, useState } from "react"
import * as THREE from "three"
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js"
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js"
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js"
import { cn } from "@workspace/ui/lib/utils"
import "./studio.css"

/**
 * A GLB you can turn and zoom, on plain three.js (no React renderer). Its first animation plays; a model
 * with several gets a list to pick from.
 * Renders only while the pointer moves it or an animation plays, and frees the GPU context on unmount.
 */
export function GlbView({
  src,
  className,
  onPick,
  marks,
  onBones,
}: {
  src: string
  className?: string
  /** A click (not a drag) on the model, in the model's own coordinates. */
  onPick?: (point: [number, number, number]) => void
  /** Spheres to show on the model; `size` is their radius as a share of its height. `through` shows
   * one that sits inside the model, such as a joint. */
  marks?: { point: [number, number, number]; size: number; through?: boolean }[]
  /** The model's joints and where they are at rest, once it has loaded. */
  onBones?: (bones: { name: string; point: [number, number, number] }[]) => void
}) {
  const host = useRef<HTMLDivElement>(null)
  const [state, setState] = useState<"loading" | "ready" | "error">("loading")
  const [error, setError] = useState("")
  const [clips, setClips] = useState<string[]>([])
  const play = useRef<(index: number) => void>(() => {})
  const pick = useRef(onPick)
  const wanted = useRef(marks)
  const bonesFound = useRef(onBones)
  const draw = useRef<() => void>(() => {})

  useEffect(() => {
    pick.current = onPick
    wanted.current = marks
    bonesFound.current = onBones
    draw.current()
  }, [onPick, marks, onBones])

  useEffect(() => {
    const el = host.current
    if (!el) return
    let disposed = false
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    el.appendChild(renderer.domElement)

    const scene = new THREE.Scene()
    const pmrem = new THREE.PMREMGenerator(renderer)
    const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture
    scene.environment = envTex
    const camera = new THREE.PerspectiveCamera(40, 1, 0.01, 1000)
    const controls = new OrbitControls(camera, renderer.domElement)
    controls.enableDamping = true
    const grid = new THREE.GridHelper(2, 10, 0x666666, 0x333333)
    scene.add(grid)

    const clock = new THREE.Clock()
    let mixer: THREE.AnimationMixer | null = null
    let frame = 0

    const resize = () => {
      const w = el.clientWidth || 1
      const h = el.clientHeight || 1
      renderer.setSize(w, h, false)
      renderer.domElement.style.width = "100%"
      renderer.domElement.style.height = "100%"
      camera.aspect = w / h
      camera.updateProjectionMatrix()
    }
    const observer = new ResizeObserver(resize)
    observer.observe(el)
    resize()

    const loop = () => {
      if (disposed) return
      frame = requestAnimationFrame(loop)
      const dt = clock.getDelta()
      mixer?.update(dt)
      controls.update()
      renderer.render(scene, camera)
    }

    let model: THREE.Object3D | null = null
    let height = 1
    const dots = new THREE.Group()
    scene.add(dots)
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
    draw.current = () => {
      dots.clear()
      for (const mark of wanted.current ?? []) {
        const sphere = new THREE.Mesh(dot, mark.through ? inside : red)
        sphere.position.set(...mark.point)
        sphere.scale.setScalar(mark.size * height)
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
      if (!pick.current || !model || !from) return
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
      const hit = ray.intersectObject(model, true)[0]
      if (hit) pick.current([hit.point.x, hit.point.y, hit.point.z])
    }
    renderer.domElement.addEventListener("pointerdown", onDown)
    renderer.domElement.addEventListener("pointerup", onUp)

    new GLTFLoader().load(
      src,
      (gltf) => {
        if (disposed) return
        const root = gltf.scene
        scene.add(root)
        const box = new THREE.Box3().setFromObject(root)
        const size = box.getSize(new THREE.Vector3())
        const centre = box.getCenter(new THREE.Vector3())
        const radius = Math.max(size.length() / 2, 0.01)
        grid.scale.setScalar(Math.max(radius, 0.5))
        grid.position.y = box.min.y
        model = root
        height = size.y || 1
        if (bonesFound.current) {
          root.updateMatrixWorld(true)
          const bones: { name: string; point: [number, number, number] }[] = []
          root.traverse((o) => {
            if (!(o as THREE.Bone).isBone) return
            const at = o.getWorldPosition(new THREE.Vector3())
            // userData.name is the name in the file; three.js rewrites its own copy.
            bones.push({ name: (o.userData.name as string) || o.name, point: [at.x, at.y, at.z] })
          })
          bonesFound.current(bones)
        }
        draw.current()
        camera.near = radius / 100
        camera.far = radius * 100
        camera.position
          .copy(centre)
          .add(
            new THREE.Vector3(1, 0.7, 1.4)
              .normalize()
              .multiplyScalar(radius * 2.6)
          )
        camera.updateProjectionMatrix()
        controls.target.copy(centre)
        if (gltf.animations.length) {
          mixer = new THREE.AnimationMixer(root)
          play.current = (index) => {
            mixer?.stopAllAction()
            const clip = gltf.animations[index]
            if (clip) mixer?.clipAction(clip).play()
          }
          play.current(0)
        }
        setClips(gltf.animations.map((a, i) => a.name || `Clip ${i + 1}`))
        setState("ready")
        loop()
      },
      undefined,
      (e) => {
        if (disposed) return
        setError(e instanceof Error ? e.message : String(e))
        setState("error")
      }
    )

    return () => {
      disposed = true
      play.current = () => {}
      draw.current = () => {}
      renderer.domElement.removeEventListener("pointerdown", onDown)
      renderer.domElement.removeEventListener("pointerup", onUp)
      cancelAnimationFrame(frame)
      observer.disconnect()
      controls.dispose()
      scene.traverse((o) => {
        const mesh = o as THREE.Mesh
        mesh.geometry?.dispose()
        const mats = Array.isArray(mesh.material)
          ? mesh.material
          : mesh.material
            ? [mesh.material]
            : []
        for (const m of mats) {
          for (const v of Object.values(m))
            if (v instanceof THREE.Texture) v.dispose()
          m.dispose()
        }
      })
      envTex.dispose()
      pmrem.dispose()
      renderer.dispose()
      renderer.forceContextLoss()
      renderer.domElement.remove()
    }
  }, [src])

  return (
    <div
      ref={host}
      className={cn("checker relative overflow-hidden rounded-lg", className)}
    >
      {clips.length > 1 && (
        <select
          key={src}
          aria-label="Animation"
          onChange={(e) => play.current(Number(e.target.value))}
          className="absolute bottom-2 left-2 z-10 rounded-md border bg-background px-2 py-1 text-xs"
        >
          {clips.map((name, i) => (
            <option key={i} value={i}>
              {name}
            </option>
          ))}
        </select>
      )}
      {state === "loading" && (
        <div className="absolute inset-0 animate-pulse bg-muted/40" />
      )}
      {state === "error" && (
        <p className="absolute inset-0 flex items-center justify-center p-4 text-center text-xs text-muted-foreground">
          Could not show this model: {error}
        </p>
      )}
    </div>
  )
}
