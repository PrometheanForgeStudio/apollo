"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { EyeIcon, PencilIcon, PlusIcon, Trash2Icon } from "lucide-react"

import { errorMessage } from "@workspace/api-client"
import { api, type Schemas } from "@workspace/app-shell/api"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@workspace/ui/components/alert-dialog"
import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
} from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemTitle,
} from "@workspace/ui/components/item"
import { Switch } from "@workspace/ui/components/switch"
import { Textarea } from "@workspace/ui/components/textarea"

import { useAuth } from "@workspace/app-shell/auth-provider"

type Settings = Schemas["AiSettings"]
type Skill = Schemas["SkillOut"]
type Note = Schemas["NoteOut"]

/** An open skill. `name` is empty while a new one is being written. */
type Editing = {
  isNew: boolean
  own: boolean
  name: string
  description: string
  instructions: string
}

export function AgentSettingsView() {
  const { t } = useTranslation("ai")
  const { user } = useAuth()
  const [settings, setSettings] = React.useState<Settings | null>(null)
  const [skills, setSkills] = React.useState<Skill[]>([])
  const [notes, setNotes] = React.useState<Note[]>([])
  const [error, setError] = React.useState<string | null>(null)

  const load = React.useCallback(async () => {
    const [saved, listed, kept] = await Promise.all([
      api.GET("/api/settings/ai"),
      api.GET("/api/ai/skills"),
      api.GET("/api/ai/notes"),
    ])
    if (saved.data) setSettings(saved.data)
    setSkills(listed.data ?? [])
    setNotes(kept.data ?? [])
  }, [])
  React.useEffect(() => {
    if (user.is_admin) void load()
  }, [load, user.is_admin])

  if (!user.is_admin) return <p>{t("agent.adminOnly")}</p>

  /** Changes a few settings on top of the latest ones, so other pages' saves stay. */
  async function save(changes: Partial<Settings>) {
    setError(null)
    const current = await api.GET("/api/settings/ai")
    if (!current.data) return setError(errorMessage(current.error))
    const { data, error } = await api.PUT("/api/settings/ai", {
      body: { ...current.data, ...changes },
    })
    if (!data) return setError(errorMessage(error))
    setSettings(data)
    await load()
  }

  return (
    <div className="flex flex-col gap-4">
      {error && <p className="text-sm text-destructive">{error}</p>}
      {settings && (
        <Instructions saved={settings.instructions ?? ""} onSave={save} />
      )}
      <Skills
        skills={skills}
        onToggle={(name, enabled) => {
          const off = new Set(settings?.disabled_skills)
          if (enabled) off.delete(name)
          else off.add(name)
          void save({ disabled_skills: [...off] })
        }}
        onChanged={load}
      />
      <Notes notes={notes} onChanged={load} />
    </div>
  )
}

function Instructions({
  saved,
  onSave,
}: {
  saved: string
  onSave: (changes: Partial<Settings>) => Promise<void>
}) {
  const { t } = useTranslation("ai")
  const [text, setText] = React.useState(saved)
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("agent.instructions.title")}</CardTitle>
        <CardDescription>{t("agent.instructions.description")}</CardDescription>
      </CardHeader>
      <CardContent>
        <form
          className="flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            void onSave({ instructions: text })
          }}
        >
          <Textarea
            aria-label={t("agent.instructions.title")}
            value={text}
            maxLength={8000}
            rows={6}
            onChange={(e) => setText(e.target.value)}
          />
          <Button type="submit" className="self-start" disabled={text === saved}>
            {t("agent.save")}
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}

function Skills({
  skills,
  onToggle,
  onChanged,
}: {
  skills: Skill[]
  onToggle: (name: string, enabled: boolean) => void
  onChanged: () => Promise<void>
}) {
  const { t } = useTranslation("ai")
  const [editing, setEditing] = React.useState<Editing | null>(null)
  const [removing, setRemoving] = React.useState<string | null>(null)
  const [error, setError] = React.useState<string | null>(null)

  async function open(name: string) {
    setError(null)
    const { data, error } = await api.GET("/api/ai/skills/{name}", {
      params: { path: { name } },
    })
    if (!data) return setError(errorMessage(error))
    setEditing({ ...data, isNew: false })
  }

  async function remove(name: string) {
    const { error } = await api.DELETE("/api/ai/skills/{name}", {
      params: { path: { name } },
    })
    setRemoving(null)
    if (error) return setError(errorMessage(error))
    await onChanged()
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("agent.skills.title")}</CardTitle>
        <CardDescription>{t("agent.skills.description")}</CardDescription>
        <CardAction>
          <Button
            size="sm"
            onClick={() =>
              setEditing({
                isNew: true,
                own: true,
                name: "",
                description: "",
                instructions: "",
              })
            }
          >
            <PlusIcon data-icon="inline-start" />
            {t("agent.skills.add")}
          </Button>
        </CardAction>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {error && <p className="text-sm text-destructive">{error}</p>}
        <ItemGroup className="gap-2">
          {skills.map((skill) => (
            <Item key={skill.name} variant="outline" size="sm">
              <ItemContent>
                <ItemTitle>
                  {skill.name}
                  {!skill.own && (
                    <Badge variant="secondary">{t("agent.skills.builtIn")}</Badge>
                  )}
                </ItemTitle>
                <ItemDescription>{skill.description}</ItemDescription>
              </ItemContent>
              <ItemActions>
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={t(
                    skill.own ? "agent.skills.edit" : "agent.skills.view",
                    { name: skill.name }
                  )}
                  onClick={() => void open(skill.name)}
                >
                  {skill.own ? <PencilIcon /> : <EyeIcon />}
                </Button>
                {skill.own && (
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    aria-label={t("agent.skills.remove", { name: skill.name })}
                    onClick={() => setRemoving(skill.name)}
                  >
                    <Trash2Icon />
                  </Button>
                )}
                <Switch
                  aria-label={t("agent.skills.enabled", { name: skill.name })}
                  checked={skill.enabled}
                  onCheckedChange={(on) => onToggle(skill.name, on)}
                />
              </ItemActions>
            </Item>
          ))}
        </ItemGroup>
      </CardContent>
      {editing && (
        <SkillDialog
          skill={editing}
          taken={skills.map((s) => s.name)}
          onClose={() => setEditing(null)}
          onSaved={async () => {
            setEditing(null)
            await onChanged()
          }}
        />
      )}
      <AlertDialog
        open={removing !== null}
        onOpenChange={(open) => !open && setRemoving(null)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {t("agent.skills.removeTitle", { name: removing })}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {t("agent.skills.removeDescription")}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{t("agent.cancel")}</AlertDialogCancel>
            <AlertDialogAction
              variant="destructive"
              onClick={() => removing && void remove(removing)}
            >
              {t("agent.delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </Card>
  )
}

function SkillDialog({
  skill,
  taken,
  onClose,
  onSaved,
}: {
  skill: Editing
  taken: string[]
  onClose: () => void
  onSaved: () => Promise<void>
}) {
  const { t } = useTranslation("ai")
  const [draft, setDraft] = React.useState(skill)
  const [error, setError] = React.useState<string | null>(null)
  const set = (changes: Partial<Editing>) => setDraft({ ...draft, ...changes })

  async function save(e: React.FormEvent) {
    e.preventDefault()
    // A new skill must not overwrite another.
    if (draft.isNew && taken.includes(draft.name))
      return setError(t("agent.skills.taken"))
    const { data, error } = await api.PUT("/api/ai/skills/{name}", {
      params: { path: { name: draft.name } },
      body: {
        description: draft.description,
        instructions: draft.instructions,
      },
    })
    if (!data) return setError(errorMessage(error))
    await onSaved()
  }

  return (
    <Dialog open={true} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-2xl">
        <form onSubmit={(e) => void save(e)} className="flex flex-col gap-4">
          <DialogHeader>
            <DialogTitle>
              {draft.isNew ? t("agent.skills.add") : draft.name}
            </DialogTitle>
            <DialogDescription>
              {t(
                draft.own
                  ? "agent.skills.editHelp"
                  : "agent.skills.builtInHelp"
              )}
            </DialogDescription>
          </DialogHeader>
          <FieldGroup>
            {draft.isNew && (
              <Field>
                <FieldLabel htmlFor="skill-name">
                  {t("agent.skills.name")}
                </FieldLabel>
                <Input
                  id="skill-name"
                  value={draft.name}
                  required
                  maxLength={64}
                  pattern="[a-z0-9][a-z0-9\-]*"
                  onChange={(e) => set({ name: e.target.value })}
                />
                <FieldDescription>
                  {t("agent.skills.nameHelp")}
                </FieldDescription>
              </Field>
            )}
            <Field>
              <FieldLabel htmlFor="skill-description">
                {t("agent.skills.when")}
              </FieldLabel>
              <Input
                id="skill-description"
                value={draft.description}
                required
                maxLength={500}
                readOnly={!draft.own}
                onChange={(e) => set({ description: e.target.value })}
              />
            </Field>
            <Field>
              <FieldLabel htmlFor="skill-instructions">
                {t("agent.skills.instructions")}
              </FieldLabel>
              <Textarea
                id="skill-instructions"
                value={draft.instructions}
                required
                maxLength={50000}
                rows={14}
                className="max-h-[50dvh] font-mono text-xs"
                readOnly={!draft.own}
                onChange={(e) => set({ instructions: e.target.value })}
              />
            </Field>
          </FieldGroup>
          {error && <p className="text-sm text-destructive">{error}</p>}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              {t("agent.cancel")}
            </Button>
            {draft.own && <Button type="submit">{t("agent.save")}</Button>}
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function Notes({
  notes,
  onChanged,
}: {
  notes: Note[]
  onChanged: () => Promise<void>
}) {
  const { t } = useTranslation("ai")
  const [error, setError] = React.useState<string | null>(null)

  async function forget(id: number) {
    const { error } = await api.DELETE("/api/ai/notes/{note_id}", {
      params: { path: { note_id: id } },
    })
    if (error) return setError(errorMessage(error))
    await onChanged()
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("agent.notes.title")}</CardTitle>
        <CardDescription>{t("agent.notes.description")}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        {error && <p className="text-sm text-destructive">{error}</p>}
        {!notes.length && (
          <p className="text-sm text-muted-foreground">
            {t("agent.notes.empty")}
          </p>
        )}
        <ItemGroup className="gap-2">
          {notes.map((note) => (
            <Item key={note.id} variant="outline" size="sm">
              <ItemContent>
                <ItemDescription className="line-clamp-none">
                  {note.text}
                </ItemDescription>
              </ItemContent>
              <ItemActions>
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={t("agent.notes.forget", { number: note.id })}
                  onClick={() => void forget(note.id)}
                >
                  <Trash2Icon />
                </Button>
              </ItemActions>
            </Item>
          ))}
        </ItemGroup>
      </CardContent>
    </Card>
  )
}
