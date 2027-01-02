/** What Apollo gives the workflow editor: its node families and icons, and where files go. */
import {
  AudioLinesIcon,
  BoxIcon,
  FileIcon,
  FolderIcon,
  Gamepad2Icon,
  ImageIcon,
  PackageCheckIcon,
  PackageIcon,
  PuzzleIcon,
  SparklesIcon,
  StoreIcon,
  TypeIcon,
  WorkflowIcon,
  WrenchIcon,
} from "lucide-react"

import type { EditorHost } from "@workspace/flow-editor/host"
import { createShortcuts } from "@workspace/flow/shortcuts"

import { done, failed } from "@workspace/studio-web/ui"
import i18n from "@/lib/i18n"
import { MODEL_FILE, uploadModel } from "@workspace/studio-web/upload"

/** The wheel's families, and the first words of the node types behind each. */
const FAMILIES = [
  { name: "image", icon: ImageIcon, words: ["image"] },
  { name: "game", icon: Gamepad2Icon, words: ["sprite", "tile", "mask"] },
  { name: "mesh", icon: BoxIcon, words: ["mesh", "rig"] },
  { name: "ai", icon: SparklesIcon, words: ["diffusion", "comfy", "agent"] },
  { name: "audio", icon: AudioLinesIcon, words: ["audio"] },
  { name: "basic", icon: WrenchIcon, words: ["basic", "text", "utility"] },
  { name: "files", icon: FolderIcon, words: ["file", "market"] },
  {
    name: "output",
    icon: PackageCheckIcon,
    words: ["check", "export", "engine", "godot", "preview", "version"],
  },
] as const

/** The node that reads a dropped file, by its name. */
const READERS: [RegExp, string][] = [
  [/\.(png|jpe?g|webp|exr)$/i, "file.picture"],
  [/\.(wav|ogg|mp3|flac)$/i, "file.audio"],
  [/\.(mp4|mov|webm)$/i, "file.video"],
  [/\.bvh$/i, "file.motion"],
  [/\.(pdf|md|txt)$/i, "file.document"],
  [MODEL_FILE, "file.mesh"],
]

export const EDITOR_HOST: EditorHost = {
  shortcuts: createShortcuts("apollo.nodes"),
  families: (types) => {
    const word = (type: string) => type.split(".")[0]!
    const known: string[] = FAMILIES.flatMap((f) => [...f.words])
    return [
      ...FAMILIES.map((family) => ({
        ...family,
        label: i18n.t(`studio:workflows.families.${family.name}`),
      })),
      // Subgraphs, node packs and whatever else there is.
      {
        name: "rest",
        label: i18n.t("studio:workflows.families.more"),
        icon: PuzzleIcon,
        words: types.map(word).filter((w) => !known.includes(w)),
      },
    ]
  },
  icons: {
    audio: AudioLinesIcon,
    basic: WorkflowIcon,
    engine: PackageIcon,
    export: PackageIcon,
    file: FileIcon,
    image: ImageIcon,
    market: StoreIcon,
    mask: ImageIcon,
    mesh: BoxIcon,
    rig: BoxIcon,
    sprite: ImageIcon,
    tile: ImageIcon,
    text: TypeIcon,
  },
  files: {
    // A model is what the files beside it belong to.
    main: (files) => files.find((f) => MODEL_FILE.test(f.name)) ?? files[0]!,
    read: async (files, main) => {
      const type = READERS.find(([name]) => name.test(main.name))?.[1]
      return type
        ? { type, params: { path: await uploadModel(files) } }
        : null
    },
  },
  done,
  failed,
}
