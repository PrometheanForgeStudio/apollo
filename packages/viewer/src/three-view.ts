/** The 3D viewer's scene, without React: loading, ways of shading, sizes and camera views. */

import * as THREE from "three"
import { DRACOLoader } from "three/examples/jsm/loaders/DRACOLoader.js"
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js"
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js"
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js"

export type Shading = "lit" | "unlit" | "clay" | "normals" | "uv" | "faces"
export type Look = {
  shading: Shading
  wire: boolean
  grid: boolean
  size: boolean
  bones: boolean
  /** A finish's name (glTF material variant); "" is the model as it is. */
  finish: string
}
export const PLAIN: Look = {
  shading: "lit",
  wire: false,
  grid: true,
  size: false,
  bones: false,
  finish: "",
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
  bottom: [0, -1, 0.0001],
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
  finishes: string[]
  /** A finish's main colour, as CSS, for its swatch. */
  swatches: Record<string, string>
  details: Details
  mixer: THREE.AnimationMixer
  apply: (look: Look) => void
  dispose: () => void
}

export type Details = {
  vertices: number
  meshes: string[]
  materials: { name: string; textures: string[] }[]
  clips: { name: string; seconds: number }[]
  extensions: string[]
  generator: string
}

export type Camera = {
  position: [number, number, number]
  target: [number, number, number]
}

type Variants = { variants?: { name: string }[] }
type Mappings = { mappings?: { material: number; variants: number[] }[] }

/** KHR_materials_variants, which GLTFLoader leaves to us: per mesh, the material of each finish. */
async function finishesOf(
  gltf: Awaited<ReturnType<GLTFLoader["loadAsync"]>>,
  meshes: THREE.Mesh[]
) {
  const json = gltf.parser.json as {
    extensions?: { KHR_materials_variants?: Variants }
  }
  const names = (json.extensions?.KHR_materials_variants?.variants ?? []).map(
    (v) => v.name
  )
  const found = new Map<THREE.Mesh, Map<string, THREE.Material>>()
  for (const mesh of names.length ? meshes : []) {
    const extension = mesh.userData.gltfExtensions?.KHR_materials_variants as
      Mappings | undefined
    const byName = new Map<string, THREE.Material>()
    for (const mapping of extension?.mappings ?? []) {
      const material = (await gltf.parser.getDependency(
        "material",
        mapping.material
      )) as THREE.Material
      // Skinning, vertex colours and flat shading need the loader's per-mesh adjustments.
      const copy = mesh.clone(false) as THREE.Mesh
      copy.material = material
      gltf.parser.assignFinalMaterial(copy)
      for (const i of mapping.variants)
        if (names[i]) byName.set(names[i], copy.material as THREE.Material)
    }
    found.set(mesh, byName)
  }
  return { names, found }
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
  if (shading === "faces") {
    // The back of a surface in red: an inside-out or open part shows at once.
    const material = new THREE.MeshStandardMaterial({
      color: 0x9ca3af,
      roughness: 0.8,
      side: THREE.DoubleSide,
    })
    material.onBeforeCompile = (shader) => {
      shader.fragmentShader = shader.fragmentShader.replace(
        "#include <dithering_fragment>",
        "#include <dithering_fragment>\n if (!gl_FrontFacing) gl_FragColor = vec4(0.85, 0.08, 0.08, 1.0);"
      )
    }
    return material
  }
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

function describe(
  gltf: Awaited<ReturnType<GLTFLoader["loadAsync"]>>,
  meshes: THREE.Mesh[],
  vertices: number
): Details {
  const json = gltf.parser.json as {
    asset?: { generator?: string }
    extensionsUsed?: string[]
  }
  const materials = new Map<string, Set<string>>()
  for (const mesh of meshes) {
    for (const material of [mesh.material].flat()) {
      const textures =
        materials.get(material.name || "(unnamed)") ?? new Set<string>()
      for (const [slot, value] of Object.entries(material)) {
        if (!(value instanceof THREE.Texture)) continue
        const image = value.image as
          { width?: number; height?: number } | undefined
        textures.add(`${slot} ${image?.width ?? "?"}×${image?.height ?? "?"}`)
      }
      materials.set(material.name || "(unnamed)", textures)
    }
  }
  return {
    vertices,
    meshes: meshes.map((m) => (m.userData.name as string) || m.name || "mesh"),
    materials: [...materials].map(([name, textures]) => ({
      name,
      textures: [...textures],
    })),
    clips: gltf.animations.map((a, i) => ({
      name: a.name || `Clip ${i + 1}`,
      seconds: a.duration,
    })),
    extensions: json.extensionsUsed ?? [],
    generator: json.asset?.generator ?? "",
  }
}

/** Width, height and depth written beside the size box. */
function sizeLabels(box: THREE.Box3, size: THREE.Vector3, radius: number) {
  const group = new THREE.Group()
  const made: { dispose: () => void }[] = []
  const at = box.getCenter(new THREE.Vector3())
  const places: [string, number, THREE.Vector3][] = [
    ["W", size.x, new THREE.Vector3(at.x, box.min.y, box.max.z)],
    ["H", size.y, new THREE.Vector3(box.max.x, at.y, box.max.z)],
    ["D", size.z, new THREE.Vector3(box.max.x, box.min.y, at.z)],
  ]
  for (const [axis, metres, where] of places) {
    const canvas = document.createElement("canvas")
    canvas.width = 256
    canvas.height = 64
    const g = canvas.getContext("2d")!
    g.fillStyle = "rgba(17,17,17,0.8)"
    g.fillRect(0, 0, 256, 64)
    g.fillStyle = "#f59e0b"
    g.font = "bold 34px sans-serif"
    g.textAlign = "center"
    g.textBaseline = "middle"
    g.fillText(`${axis} ${metres.toFixed(3)} m`, 128, 34)
    const map = new THREE.CanvasTexture(canvas)
    map.colorSpace = THREE.SRGBColorSpace
    const material = new THREE.SpriteMaterial({ map, depthTest: false })
    const sprite = new THREE.Sprite(material)
    sprite.position.copy(where)
    sprite.scale.set(radius * 0.48, radius * 0.12, 1)
    group.add(sprite)
    made.push(map, material)
  }
  return { group, dispose: () => made.forEach((m) => m.dispose()) }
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
  // glTF's front is +Z: an arrow on the floor says which way the model faces.
  const front = new THREE.ArrowHelper(
    new THREE.Vector3(0, 0, 1),
    new THREE.Vector3(0, box.min.y, box.max.z + radius * 0.08),
    radius * 0.5,
    0x3b82f6,
    radius * 0.14,
    radius * 0.09
  )
  const labels = sizeLabels(box, size, radius)
  scene.add(grid, bounds, skeleton, front, labels.group)

  const meshes: THREE.Mesh[] = []
  const originals = new Map<THREE.Mesh, THREE.Material | THREE.Material[]>()
  let triangles = 0
  let skinned = false
  let vertices = 0
  root.traverse((o) => {
    const mesh = o as THREE.Mesh
    if (!mesh.isMesh) return
    vertices += mesh.geometry.attributes.position?.count ?? 0
    meshes.push(mesh)
    originals.set(mesh, mesh.material)
    const g = mesh.geometry
    triangles += (g.index?.count ?? g.attributes.position?.count ?? 0) / 3
    skinned ||= (mesh as THREE.SkinnedMesh).isSkinnedMesh === true
  })

  const finishes = await finishesOf(gltf, meshes)
  const swatches: Record<string, string> = {}
  for (const name of finishes.names) {
    for (const byName of finishes.found.values()) {
      const material = byName.get(name) as
        THREE.MeshStandardMaterial | undefined
      if (material?.color) {
        swatches[name] = `#${material.color.getHexString()}`
        break
      }
    }
  }
  const details = describe(gltf, meshes, vertices)
  const uv = checker()
  const made = new Set<THREE.Material>()
  const drop = () => {
    for (const m of made) m.dispose()
    made.clear()
  }
  const apply = (look: Look) => {
    drop()
    for (const mesh of meshes) {
      const own =
        finishes.found.get(mesh)?.get(look.finish) ?? originals.get(mesh)!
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
    grid.visible = front.visible = look.grid
    bounds.visible = labels.group.visible = look.size
    skeleton.visible = look.bones
  }
  apply(PLAIN)

  const dispose = () => {
    drop()
    uv.dispose()
    for (const [mesh, own] of originals) {
      mesh.geometry.dispose()
      const others = finishes.found.get(mesh)?.values() ?? []
      for (const m of [own, ...others].flat()) {
        for (const v of Object.values(m))
          if (v instanceof THREE.Texture) v.dispose()
        m.dispose()
      }
    }
    grid.dispose()
    front.dispose()
    labels.dispose()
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
    finishes: finishes.names,
    swatches,
    details,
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

/** Turns the camera round its target: azimuth 0 is the front, `distance` is in model radii. */
export function orbit(
  camera: THREE.PerspectiveCamera,
  target: THREE.Vector3,
  box: THREE.Box3,
  to: {
    view?: View
    azimuth?: number
    elevation?: number
    distance?: number
    target?: number[]
  }
) {
  if (to.view) frame(camera, target, box, to.view)
  const radius = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 0.01)
  const offset = new THREE.Spherical().setFromVector3(
    camera.position.clone().sub(target)
  )
  if (to.target) target.set(to.target[0]!, to.target[1]!, to.target[2]!)
  if (to.azimuth !== undefined)
    offset.theta = THREE.MathUtils.degToRad(to.azimuth)
  if (to.elevation !== undefined)
    offset.phi = THREE.MathUtils.degToRad(
      90 - THREE.MathUtils.clamp(to.elevation, -89.9, 89.9)
    )
  if (to.distance !== undefined) offset.radius = to.distance * radius
  camera.position.setFromSpherical(offset).add(target)
  camera.near = radius / 100
  camera.far = radius * 100
  camera.updateProjectionMatrix()
  camera.lookAt(target)
}

export function cameraOf(
  camera: THREE.PerspectiveCamera,
  target: THREE.Vector3
): Camera {
  return {
    position: camera.position.toArray() as Camera["position"],
    target: target.toArray() as Camera["target"],
  }
}

let renders: Promise<unknown> = Promise.resolve()

/**
 * One picture of a model from a given camera, in its own short-lived renderer. Used to show a
 * later version from where a note was written, and as a file's tile: `tile` draws it square and
 * from further off, so the whole model is inside. One at a time: browsers allow few GPU contexts.
 */
export function renderShot(
  url: string,
  from: Camera | undefined,
  mark?: [number, number, number] | null,
  tile = false
): Promise<string> {
  const run = async () => {
    const renderer = new THREE.WebGLRenderer({ antialias: true })
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    renderer.setSize(480, tile ? 480 : 360, false)
    renderer.setClearColor(0x2a2a2a)
    const pmrem = new THREE.PMREMGenerator(renderer)
    const environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture
    let model: Loaded | undefined
    try {
      model = await loadModel(url, environment)
      model.apply({ ...PLAIN, grid: false })
      const aspect = tile ? 1 : 4 / 3
      const camera = new THREE.PerspectiveCamera(40, aspect, 0.01, 1000)
      const target = new THREE.Vector3()
      frame(camera, target, model.box, "angle")
      if (from) {
        camera.position.set(...from.position)
        camera.lookAt(new THREE.Vector3(...from.target))
      } else {
        if (tile) camera.position.sub(target).multiplyScalar(1.3).add(target)
        camera.lookAt(target)
      }
      if (mark) {
        const dot = new THREE.Mesh(
          new THREE.SphereGeometry(0.02 * (model.size.y || 1), 16, 12),
          new THREE.MeshBasicMaterial({ color: 0xff3b30, depthTest: false })
        )
        dot.position.set(...mark)
        model.scene.add(dot)
      }
      renderer.render(model.scene, camera)
      return renderer.domElement.toDataURL("image/png")
    } finally {
      model?.dispose()
      environment.dispose()
      pmrem.dispose()
      renderer.dispose()
      renderer.forceContextLoss()
    }
  }
  const next = renders.then(run)
  renders = next.catch(() => undefined)
  return next
}
