import { useMemo, useState } from 'react'
import { BookOpen, Mic2, Plus, Search, Sparkles, UserRound, Users } from 'lucide-react'
import { formatShort } from '../audio'
import type { StudioClip, StudioProject, StudioVoice } from '../types'
import { ATTITUDES, LANGUAGES } from '../types'

type Tab = 'script' | 'characters' | 'voices'

interface LeftPanelProps {
  project: StudioProject
  voices: StudioVoice[]
  selectedClipId: string | null
  selectedCharacterId: string | null
  onSelectClip: (id: string) => void
  onSelectCharacter: (id: string) => void
  onAddLine: () => void
  onAddCharacter: () => void
  onAssignVoice: (voice: string) => void
}

const STATUS_DOT: Record<string, string> = {
  ready: 'bg-emerald-400',
  stale: 'bg-amber-400',
  error: 'bg-rose-400',
  generating: 'bg-sky-400 animate-pulse',
  idle: 'bg-slate-600',
}

const TYPE_LABEL: Record<string, string> = {
  dialogue: 'Diálogo',
  narration: 'Narración',
  thought: 'Pensamiento',
  ambience: 'Fondo',
  music: 'Música',
  sfx: 'Efecto',
}

export function LeftPanel({
  project,
  voices,
  selectedClipId,
  selectedCharacterId,
  onSelectClip,
  onSelectCharacter,
  onAddLine,
  onAddCharacter,
  onAssignVoice,
}: LeftPanelProps) {
  const [tab, setTab] = useState<Tab>('script')
  const [query, setQuery] = useState('')
  const [language, setLanguage] = useState('all')

  const characters = useMemo(
    () => new Map(project.characters.map((character) => [character.id, character])),
    [project.characters],
  )
  const clips = useMemo(
    () => [...project.clips].sort((a, b) => a.start - b.start),
    [project.clips],
  )
  const filteredVoices = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return voices.filter((voice) => {
      if (language !== 'all' && voice.language !== language) return false
      if (!needle) return true
      return `${voice.name} ${voice.character} ${voice.languageLabel} ${voice.styleLabel}`.toLowerCase().includes(needle)
    })
  }, [language, query, voices])

  const tabs: { id: Tab; label: string; icon: typeof BookOpen; count: number }[] = [
    { id: 'script', label: 'Guion', icon: BookOpen, count: clips.length },
    { id: 'characters', label: 'Voces', icon: Users, count: project.characters.length },
    { id: 'voices', label: 'Banco', icon: Mic2, count: voices.length },
  ]

  return (
    <aside className="studio-glass-strong flex w-[330px] shrink-0 flex-col border-r border-white/10">
      <div className="flex h-11 shrink-0 items-center gap-1 border-b border-white/10 px-2">
        {tabs.map((item) => {
          const Icon = item.icon
          const active = tab === item.id
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setTab(item.id)}
              className={`flex flex-1 items-center justify-center gap-1.5 rounded-md px-2 py-1.5 text-[11px] font-medium transition ${
                active ? 'bg-white/10 text-white' : 'text-slate-400 hover:bg-white/5 hover:text-slate-200'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {item.label}
              <span className="text-[9px] text-slate-500">{item.count}</span>
            </button>
          )
        })}
      </div>

      {tab === 'script' ? (
        <div className="flex min-h-0 flex-1 flex-col">
          <div className="flex items-center justify-between px-3 py-2">
            <span className="text-[10px] uppercase tracking-widest text-slate-500">Líneas y tiempos</span>
            <button
              type="button"
              onClick={onAddLine}
              className="flex items-center gap-1 rounded-md bg-sky-500/15 px-2 py-1 text-[10px] font-medium text-sky-300 hover:bg-sky-500/25"
            >
              <Plus className="h-3 w-3" /> Añadir
            </button>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
            {clips.length === 0 ? (
              <p className="px-2 py-6 text-center text-xs text-slate-500">
                No hay líneas. Pulsa “Añadir” o importa un guion.
              </p>
            ) : null}
            {clips.map((clip: StudioClip, index) => {
              const character = clip.characterId ? characters.get(clip.characterId) : undefined
              const active = clip.id === selectedClipId
              return (
                <button
                  key={clip.id}
                  type="button"
                  onClick={() => onSelectClip(clip.id)}
                  className={`mb-1 w-full rounded-lg border px-2 py-1.5 text-left transition ${
                    active
                      ? 'border-sky-400/60 bg-sky-400/10'
                      : 'border-transparent bg-white/[0.02] hover:border-white/10 hover:bg-white/[0.05]'
                  }`}
                >
                  <div className="flex items-center gap-1.5">
                    <span className="w-5 shrink-0 text-right font-mono text-[9px] text-slate-500">{index + 1}</span>
                    <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${STATUS_DOT[clip.status] ?? 'bg-slate-600'}`} />
                    <span className="truncate text-[11px] font-semibold" style={{ color: character?.color ?? '#94a3b8' }}>
                      {character?.name ?? TYPE_LABEL[clip.type] ?? 'Clip'}
                    </span>
                    <span className="ml-auto shrink-0 font-mono text-[9px] text-slate-500">
                      {formatShort(clip.start)} · {clip.duration.toFixed(1)}s
                    </span>
                  </div>
                  <p className="mt-0.5 line-clamp-2 pl-7 text-[11px] leading-snug text-slate-400">
                    {clip.text || 'Sin texto'}
                  </p>
                  <div className="mt-1 flex items-center gap-1 pl-7">
                    <span className="rounded bg-white/5 px-1 py-0.5 text-[8px] uppercase tracking-wide text-slate-500">
                      {TYPE_LABEL[clip.type] ?? clip.type}
                    </span>
                    <span className="rounded bg-white/5 px-1 py-0.5 text-[8px] uppercase tracking-wide text-slate-500">
                      {clip.language ?? 'es'}
                    </span>
                    {clip.attitude && clip.attitude !== 'neutral' ? (
                      <span className="rounded bg-white/5 px-1 py-0.5 text-[8px] uppercase tracking-wide text-slate-500">
                        {ATTITUDES.find((item) => item.id === clip.attitude)?.label ?? clip.attitude}
                      </span>
                    ) : null}
                  </div>
                </button>
              )
            })}
          </div>
        </div>
      ) : null}

      {tab === 'characters' ? (
        <div className="flex min-h-0 flex-1 flex-col">
          <div className="flex items-center justify-between px-3 py-2">
            <span className="text-[10px] uppercase tracking-widest text-slate-500">Reparto</span>
            <button
              type="button"
              onClick={onAddCharacter}
              className="flex items-center gap-1 rounded-md bg-sky-500/15 px-2 py-1 text-[10px] font-medium text-sky-300 hover:bg-sky-500/25"
            >
              <Plus className="h-3 w-3" /> Personaje
            </button>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
            {project.characters.length === 0 ? (
              <p className="px-2 py-6 text-center text-xs text-slate-500">
                Añade un personaje y asígnale una voz del banco.
              </p>
            ) : null}
            {project.characters.map((character) => {
              const active = character.id === selectedCharacterId
              return (
                <button
                  key={character.id}
                  type="button"
                  onClick={() => onSelectCharacter(character.id)}
                  className={`mb-1.5 w-full rounded-lg border p-2 text-left transition ${
                    active
                      ? 'border-sky-400/60 bg-sky-400/10'
                      : 'border-white/5 bg-white/[0.02] hover:border-white/10 hover:bg-white/[0.05]'
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <span className="h-7 w-1 rounded-full" style={{ backgroundColor: character.color }} />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs font-semibold text-slate-100">{character.name}</p>
                      <p className="truncate text-[10px] text-slate-500">{character.voice}</p>
                    </div>
                    <UserRound className="h-3.5 w-3.5 text-slate-600" />
                  </div>
                  <div className="mt-1.5 flex flex-wrap gap-1 pl-3">
                    <span className="rounded bg-white/5 px-1 py-0.5 text-[8px] uppercase text-slate-500">
                      {LANGUAGES.find((item) => item.id === character.language)?.label ?? character.language}
                    </span>
                    <span className="rounded bg-white/5 px-1 py-0.5 text-[8px] uppercase text-slate-500">
                      {ATTITUDES.find((item) => item.id === character.attitude)?.label ?? character.attitude}
                    </span>
                    <span className="rounded bg-white/5 px-1 py-0.5 text-[8px] uppercase text-slate-500">
                      x{character.speed.toFixed(2)}
                    </span>
                  </div>
                </button>
              )
            })}
          </div>
        </div>
      ) : null}

      {tab === 'voices' ? (
        <div className="flex min-h-0 flex-1 flex-col">
          <div className="space-y-1.5 px-3 py-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2 top-1.5 h-3.5 w-3.5 text-slate-500" />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Buscar voz…"
                className="w-full rounded-md border border-white/10 bg-black/30 py-1 pl-7 pr-2 text-[11px] text-slate-200 outline-none placeholder:text-slate-600 focus:border-sky-400/60"
              />
            </div>
            <select
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
              className="w-full rounded-md border border-white/10 bg-black/30 px-2 py-1 text-[11px] text-slate-300 outline-none focus:border-sky-400/60"
            >
              <option value="all">Todos los idiomas</option>
              {LANGUAGES.map((item) => (
                <option key={item.id} value={item.id}>{item.label}</option>
              ))}
            </select>
            <p className="flex items-center gap-1 text-[9px] text-slate-500">
              <Sparkles className="h-3 w-3" /> Se aplica al personaje o clip seleccionado.
            </p>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
            {filteredVoices.map((voice) => (
              <button
                key={voice.name}
                type="button"
                onClick={() => onAssignVoice(voice.name)}
                className="mb-1 w-full rounded-md border border-white/5 bg-white/[0.02] px-2 py-1.5 text-left hover:border-sky-400/40 hover:bg-sky-400/10"
              >
                <div className="flex items-center gap-1.5">
                  <span className="truncate text-[11px] font-medium text-slate-200">{voice.character}</span>
                  <span className="ml-auto shrink-0 rounded bg-white/5 px-1 text-[8px] uppercase text-slate-500">
                    {voice.languageLabel}
                  </span>
                </div>
                <p className="truncate text-[9px] text-slate-500">
                  {voice.gender} · {voice.styleLabel} · {voice.name}
                </p>
              </button>
            ))}
            {filteredVoices.length === 0 ? (
              <p className="px-2 py-6 text-center text-xs text-slate-500">Sin voces para ese filtro.</p>
            ) : null}
          </div>
        </div>
      ) : null}
    </aside>
  )
}
