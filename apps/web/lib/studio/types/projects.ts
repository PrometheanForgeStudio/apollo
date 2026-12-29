export type Project = {
  name: string
  title: string
  folder: string | null
  repo_root: string | null
  exists: boolean
  library: string
  assets_dir: string | null
}
export type Folders = {
  path: string
  parent: string | null
  is_project: boolean
  folders: { name: string; path: string }[]
}
export type Projects = { active: string; projects: Project[] }

export type FileEntry = {
  name: string
  path: string
  kind: string
  size: number
}

export type DesignPages = {
  folder: string | null
  pages: { name: string; title: string; size: number }[]
  suggested: { name: string; title: string; about: string }[]
}
