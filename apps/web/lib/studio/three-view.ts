/** The 3D viewer's scene, without React: loading, ways of shading, sizes and camera views. */

import * as THREE from "three"
import { DRACOLoader } from "three/examples/jsm/loaders/DRACOLoader.js"
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js"
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js"

export type Shading = "lit" | "unlit" | "clay" | "normals" | "uv"
export type Look = {
  shading: Shading
  wire: boolean
  grid: boolean
  size: boolean
  bones: boolean
}
export const PLAIN: Look = {
  shading: "lit",
  wire: false,
  grid: true,
  size: false,
  bones: false,
}

/** glTF's front is +Z and its up is +Y. */
export const VIEWS = {
  angle: [1, 0.7, 1.4],
  front: [0, 0, 1],
  back: [0, 0, -1],
  left: [-1, 0, 0],
  right: [1, 0, 0],
  // A hair off vertical, so the camera still knows which way is up.
  top: [0, 1, 0.0001],
} as const
export type View = keyof typeof VIEWS

export type Loaded = {
  scene: THREE.Scene
  root: THREE.Object3D
  box: THREE.Box3
  size: THREE.Vector3
  triangles: number
  skinned: boolean
  clips: THREE.AnimationClip[]
  mixer: THREE.AnimationMixer
  apply: (look: Look) => void
  dispose: () => void
}

let loader: GLTFLoader | undefined

/** Compressed models need decoders; both come with the app, nothing is fetched from outside. */
function gltfLoader() {
  if (!loader) {
    loader = new GLTFLoader()
    loader.setDRACOLoader(new DRACOLoader().setDecoderPath("/draco/"))
    loader.setMeshoptDecoder(MeshoptDecoder)
  }
  return loader
}

function checker() {
  const canvas = document.createElement("canvas")
  canvas.width = canvas.height = 256
  const g = canvas.getContext("2d")!
  for (let y = 0; y < 8; y++)
    for (let x = 0; x < 8; x++) {
      g.fillStyle = (x + y) % 2 ? "#3b82f6" : "#e5e7eb"
      g.fillRect(x * 32, y * 32, 32, 32)
    }
  const texture = new THREE.CanvasTexture(canvas)
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping
  texture.colorSpace = THREE.SRGBColorSpace
  return texture
}

function shaded(
  original: THREE.Material,
  shading: Shading,
  geometry: THREE.BufferGeometry,
  uv: THREE.Texture
): THREE.Material {
  const from = original as THREE.MeshStandardMaterial
  const side = original.side
  if (shading === "clay")
    return new THREE.MeshStandardMaterial({
      color: 0xb8b2a8,
      roughness: 0.85,
      side,
    })
  if (shading === "normals") return new THREE.MeshNormalMaterial({ side })
  if (shading === "uv")
    return geometry.hasAttribute("uv")
      ? new THREE.MeshBasicMaterial({ map: uv, side })
      : new THREE.MeshBasicMaterial({ color: 0x777777, side })
  return new THREE.MeshBasicMaterial({
    color: from.color ?? 0xffffff,
    map: from.map ?? null,
    vertexColors: from.vertexColors,
    transparent: from.transparent,
    opacity: from.opacity,
    alphaTest: from.alphaTest,
    side,
  })
}

export async function loadModel(
  url: string,
  environment: THREE.Texture
): Promise<Loaded> {
  const gltf = await gltfLoader().loadAsync(url)
  const root = gltf.scene
  const scene = new THREE.Scene()
  scene.environment = environment
  scene.add(root)

  const box = new THREE.Box3().setFromObject(root)
  const size = box.getSize(new THREE.Vector3())
  const radius = Math.max(size.length() / 2, 0.01)
  const grid = new THREE.GridHelper(2, 10, 0x666666, 0x333333)
  grid.scale.setScalar(Math.max(radius, 0.5))
  grid.position.y = box.min.y
  const bounds = new THREE.Box3Helper(box, 0xf59e0b)
  const skeleton = new THREE.SkeletonHelper(root)
  scene.add(grid, bounds, skeleton)

  const meshes: THREE.Mesh[] = []
  const originals = new Map<THREE.Mesh, THREE.Material | THREE.Material[]>()
  let triangles = 0
  let skinned = false
  root.traverse((o) => {
    const mesh = o as THREE.Mesh
    if (!mesh.isMesh) return
    meshes.push(mesh)
    originals.set(mesh, mesh.material)
    const g = mesh.geometry
    triangles += (g.index?.count ?? g.attributes.position?.count ?? 0) / 3
    skinned ||= (mesh as THREE.SkinnedMesh).isSkinnedMesh === true
  })

  const uv = checker()
  const made = new Set<THREE.Material>()
  const drop = () => {
    for (const m of made) m.dispose()
    made.clear()
  }
  const apply = (look: Look) => {
    drop()
    for (const mesh of meshes) {
      const own = originals.get(mesh)!
      const swap = (m: THREE.Material) => {
        if (look.shading === "lit") return m
        const next = shaded(m, look.shading, mesh.geometry, uv)
        made.add(next)
        return next
      }
      mesh.material = Array.isArray(own) ? own.map(swap) : swap(own)
      for (const m of [mesh.material].flat())
        (m as THREE.MeshBasicMaterial).wireframe = look.wire
    }
    grid.visible = look.grid
    bounds.visible = look.size
    skeleton.visible = look.bones
  }
  apply(PLAIN)

  const dispose = () => {
    drop()
    uv.dispose()
    for (const [mesh, own] of originals) {
      mesh.geometry.dispose()
      for (const m of [own].flat()) {
        for (const v of Object.values(m))
          if (v instanceof THREE.Texture) v.dispose()
        m.dispose()
      }
    }
    grid.dispose()
    bounds.dispose()
    skeleton.dispose()
  }

  return {
    scene,
    root,
    box,
    size,
    triangles: Math.round(triangles),
    skinned,
    clips: gltf.animations,
    mixer: new THREE.AnimationMixer(root),
    apply,
    dispose,
  }
}

/** Puts the camera where the whole model shows, seen from `view`. */
export function frame(
  camera: THREE.PerspectiveCamera,
  target: THREE.Vector3,
  box: THREE.Box3,
  view: View
) {
  const radius = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 0.01)
  box.getCenter(target)
  camera.near = radius / 100
  camera.far = radius * 100
  const [x, y, z] = VIEWS[view]
  camera.position
    .set(x, y, z)
    .normalize()
    .multiplyScalar(radius * 2.6)
    .add(target)
  camera.updateProjectionMatrix()
}
