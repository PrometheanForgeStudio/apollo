export type {
  Project,
  Folders,
  Projects,
  FileEntry,
} from "@workspace/studio-web/types/projects"

export type DesignPages = {
  folder: string | null
  pages: { name: string; title: string; size: number }[]
  suggested: { name: string; title: string; about: string }[]
}
