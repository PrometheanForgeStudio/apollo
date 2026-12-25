"use client"

import { useEffect, useRef, useState } from "react"
import * as THREE from "three"
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js"
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js"
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js"
import { cn } from "@workspace/ui/lib/utils"
import "./studio.css"

/**
 * A GLB you can turn and zoom, on plain three.js (no React renderer), with its first animation playing.
 * Renders only while the pointer moves it or an animation plays, and frees the GPU context on unmount.
 */
export function GlbView({
  src,
  className,
}: {
  src: string
  className?: string
}) {
  const host = useRef<HTMLDivElement>(null)
  const [state, setState] = useState<"loading" | "ready" | "error">("loading")
  const [error, setError] = useState("")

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
          mixer.clipAction(gltf.animations[0]!).play()
        }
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
