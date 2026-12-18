import { useEffect, useRef, useState } from 'react'
import { Bookmark, Copy, History, Lock, LockOpen, Mic2, Music2, Pause, Play, Plus, Scissors, ShieldCheck, SkipBack, Sparkles, Trash2, Upload, UserRound } from 'lucide-react'
import { audioUrl } from '../api'
import { formatTime } from '../audio'
import type { ClipTake, ComplianceSettings, DuckingSettings, StudioChapter, StudioCharacter, StudioClip, StudioProject, StudioVoice } from '../types'
import { ATTITUDES, DEFAULT_COMPLIANCE, DEFAULT_DUCKING, LANGUAGES } from '../types'

interface InspectorProps {
  project: StudioProject
  clip: StudioClip | null
  character: StudioCharacter | null
  voices: StudioVoice[]
  generating: boolean
  onUpdateClip: (clipId: string, fields: Partial<StudioClip>) => void
  onUpdateCharacter: (characterId: string, fields: Partial<StudioCharacter>) => void
  onDeleteClip: (clipId: string) => void
  onDeleteCharacter: (characterId: string) => void
  onGenerateClip: (clipId: string) => void
  onPreviewClip: (clip: StudioClip) => void
  onAddLineForCharacter: (characterId: string) => void
  onDuplicateClip: (clip: StudioClip) => void
  onReplaceAudio: (clipId: string, file: File) => void
  playhead: number
  onSplitClip: (clipId: string, at: number) => void
  chapter: StudioChapter | null
  onUpdateChapter: (chapterId: string, fields: Partial<StudioChapter>) => void
  onDeleteChapter: (chapterId: string) => void
  onSeek: (value: number) => void
  onUpdateDucking: (fields: Partial<DuckingSettings>) => void
  onUpdateCompliance: (fields: Partial<ComplianceSettings>) => void
  takes: ClipTake[]
  activeTakeId: string | null
  onSaveTake: (clipId: string, label?: string) => void
  onActivateTake: (clipId: string, takeId: string) => void
  onDeleteTake: (clipId: string, takeId: string) => void
}

const inputClass =
  'w-full rounded-md border border-white/10 bg-black/30 px-2 py-1 text-xs text-slate-200 outline-none focus:border-sky-400/60'
const labelClass = 'mb-1 block text-[9px] font-medium uppercase tracking-widest text-slate-500'
const COLORS = ['#38bdf8', '#f472b6', '#a78bfa', '#34d399', '#f59e0b', '#fb7185', '#22d3ee', '#c084fc']

function TakesPanel({ clip, takes, activeTakeId, onSave, onActivate, onDelete }: {
  clip: StudioClip
  takes: ClipTake[]
  activeTakeId: string | null
  onSave: (clipId: string, label?: string) => void
  onActivate: (clipId: string, takeId: string) => void
  onDelete: (clipId: string, takeId: string) => void
}) {
  const [aId, setAId] = useState<string | null>(null)
  const [bId, setBId] = useState<string | null>(null)
  const [playingId, setPlayingId] = useState<string | null>(null)
  const audioRef = useRef<HTMLAudioElement | null>(null)
  useEffect(() => () => { audioRef.current?.pause(); audioRef.current = null }, [])

  const play = (take: ClipTake) => {
    audioRef.current?.pause()
    if (playingId === take.id) {
      setPlayingId(null)
      return
    }
    const audio = new Audio(audioUrl(take.audio))
    audioRef.current = audio
    setPlayingId(take.id)
    audio.onended = () => setPlayingId((current) => (current === take.id ? null : current))
    void audio.play().catch(() => setPlayingId(null))
  }
  const takeA = aId ? takes.find((item) => item.id === aId) ?? null : null
  const takeB = bId ? takes.find((item) => item.id === bId) ?? null : null

  return (
    <div className="rounded-lg border border-white/5 bg-white/[0.02] p-2">
      <div className="mb-1.5 flex items-center gap-1.5">
        <History className="h-3 w-3 text-sky-400" />
        <span className="text-[10px] font-semibold uppercase tracking-widest text-slate-400">Tomas</span>
        <button
          type="button"
          disabled={!clip.audio}
          onClick={() => onSave(clip.id)}
          className="ml-auto rounded border border-white/10 px-1.5 py-0.5 text-[9px] text-slate-300 hover:bg-white/5 disabled:opacity-40"
          title="Guarda el audio actual como una toma nueva"
        >
          Guardar toma
        </button>
      </div>
      {takes.length === 0 ? (
        <p className="text-[10px] leading-relaxed text-slate-500">
          Aún no hay tomas. Genera el audio o pulsa “Guardar toma”; cada regeneración archiva la toma anterior.
        </p>
      ) : (
        <div className="space-y-1">
          {takes.map((take) => {
            const active = take.id === activeTakeId
            const isA = take.id === aId
            const isB = take.id === bId
            return (
              <div key={take.id} className={`rounded-md border px-2 py-1.5 ${active ? 'border-amber-400/40 bg-amber-400/10' : 'border-white/5 bg-black/20'}`}>
                <div className="flex items-center gap-1.5">
                  <span className="truncate text-[10px] font-medium text-slate-200">{take.label} · {take.attitude} {take.unverified?'(original sin verificar)':''}</span>
                  {active ? <span className="rounded bg-amber-400/20 px-1 text-[8px] uppercase text-amber-300">Activa</span> : null}
                  <span className="ml-auto shrink-0 font-mono text-[9px] text-slate-500">
                    {Number(take.duration ?? take.sourceDuration ?? 0).toFixed(1)}s
                  </span>
                </div>
                <p className="truncate text-[9px] text-slate-500">
                  {take.voice ?? '—'} · {String(take.createdAt ?? '').slice(0, 16).replace('T', ' ')}
                </p>
                <div className="mt-1 flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => play(take)}
                    className="flex h-5 items-center gap-1 rounded border border-white/10 px-1.5 text-[9px] text-slate-300 hover:bg-white/5"
                    title="Escuchar toma"
                  >
                    {playingId === take.id ? <Pause className="h-2.5 w-2.5" /> : <Play className="h-2.5 w-2.5" />}
                    Escuchar
                  </button>
                  <button
                    type="button"
                    onClick={() => setAId((current) => (current === take.id ? null : take.id))}
                    className={`h-5 w-5 rounded border text-[9px] font-semibold ${isA ? 'border-sky-400 bg-sky-400/20 text-sky-300' : 'border-white/10 text-slate-400 hover:bg-white/5'}`}
                    title="Marcar como A para comparar"
                  >
                    A
                  </button>
                  <button
                    type="button"
                    onClick={() => setBId((current) => (current === take.id ? null : take.id))}
                    className={`h-5 w-5 rounded border text-[9px] font-semibold ${isB ? 'border-violet-400 bg-violet-400/20 text-violet-300' : 'border-white/10 text-slate-400 hover:bg-white/5'}`}
                    title="Marcar como B para comparar"
                  >
                    B
                  </button>
                  {!active ? (
                    <button
                      type="button"
                      disabled={Boolean(clip.locked)}
                      onClick={() => onActivate(clip.id, take.id)}
                      className="ml-auto rounded border border-emerald-400/30 px-1.5 py-0.5 text-[9px] text-emerald-300 hover:bg-emerald-400/10 disabled:opacity-35"
                      title={clip.locked ? 'Clip bloqueado' : 'Fijar esta toma como audio del clip'}
                    >
                      Usar
                    </button>
                  ) : null}
                  {!active ? (
                    <button
                      type="button"
                      onClick={() => onDelete(clip.id, take.id)}
                      className="rounded p-0.5 text-slate-500 hover:text-rose-300"
                      title="Eliminar toma"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  ) : null}
                </div>
              </div>
            )
          })}
        </div>
      )}
      {takeA || takeB ? (
        <div className="mt-1.5 flex items-center gap-1.5 rounded-md border border-white/10 bg-black/20 px-2 py-1">
          <span className="text-[9px] font-semibold uppercase tracking-widest text-slate-500">A/B</span>
          <button
            type="button"
            disabled={!takeA}
            onClick={() => takeA && play(takeA)}
            className="rounded border border-sky-400/30 px-1.5 py-0.5 text-[9px] text-sky-300 hover:bg-sky-400/10 disabled:opacity-35"
            title={takeA ? `Escuchar A: ${takeA.label}` : 'Marca una toma como A'}
          >
            A · {takeA?.label ?? '—'}
          </button>
          <button
            type="button"
            disabled={!takeB}
            onClick={() => takeB && play(takeB)}
            className="truncate rounded border border-violet-400/30 px-1.5 py-0.5 text-[9px] text-violet-300 hover:bg-violet-400/10 disabled:opacity-35"
            title={takeB ? `Escuchar B: ${takeB.label}` : 'Marca una toma como B'}
          >
            B · {takeB?.label ?? '—'}
          </button>
        </div>
      ) : null}
    </div>
  )
}

function VoiceSelect({ value, onChange, voices }: { value: string; onChange: (value: string) => void; voices: StudioVoice[] }) {
  const groups = new Map<string, StudioVoice[]>()
  for (const voice of voices) {
    const list = groups.get(voice.language) ?? []
    list.push(voice)
    groups.set(voice.language, list)
  }
  return (
    <select value={value} onChange={(event) => onChange(event.target.value)} className={inputClass}>
      {[...groups.entries()].map(([language, list]) => (
        <optgroup key={language} label={LANGUAGES.find((item) => item.id === language)?.label ?? language}>
          {list.map((voice) => (
            <option key={voice.name} value={voice.name}>
              {voice.character} · {voice.gender} · {voice.styleLabel}
            </option>
          ))}
        </optgroup>
      ))}
    </select>
  )
}

export function Inspector({
  project,
  clip,
  character,
  voices,
  generating,
  onUpdateClip,
  onUpdateCharacter,
  onDeleteClip,
  onDeleteCharacter,
  onGenerateClip,
  onPreviewClip,
  onAddLineForCharacter,
  onDuplicateClip,
  onReplaceAudio,
  playhead,
  onSplitClip,
  chapter,
  onUpdateChapter,
  onDeleteChapter,
  onSeek,
  onUpdateDucking,
  onUpdateCompliance,
  takes,
  activeTakeId,
  onSaveTake,
  onActivateTake,
  onDeleteTake,
}: InspectorProps) {
  if (clip) {
    const owner = clip.characterId ? project.characters.find((item) => item.id === clip.characterId) : null
    const isVoice = clip.type === 'dialogue' || clip.type === 'narration' || clip.type === 'thought'
    return (
      <aside className="studio-glass-strong flex w-[310px] shrink-0 flex-col border-l border-white/10">
        <div className="flex h-11 shrink-0 items-center gap-2 border-b border-white/10 px-3">
          <Mic2 className="h-3.5 w-3.5 text-sky-400" />
          <span className="text-[11px] font-semibold text-slate-200">Inspector del clip</span>
          <button
            type="button"
            onClick={() => onUpdateClip(clip.id, { locked: !clip.locked })}
            className={`ml-auto flex items-center gap-1 rounded border px-1.5 py-0.5 text-[9px] ${
              clip.locked
                ? 'border-amber-400/40 bg-amber-400/15 text-amber-300'
                : 'border-white/10 text-slate-400 hover:bg-white/5'
            }`}
            title={clip.locked ? 'Desbloquear clip' : 'Bloquear clip para proteger su audio'}
          >
            {clip.locked ? <Lock className="h-3 w-3" /> : <LockOpen className="h-3 w-3" />}
            {clip.locked ? 'Bloqueado' : 'Bloquear'}
          </button>
          <span className="rounded bg-white/5 px-1.5 py-0.5 text-[9px] uppercase text-slate-500">{clip.type}</span>
        </div>
        <div className="min-h-0 flex-1 space-y-3 overflow-y-auto p-3">
          {clip.locked ? (
            <p className="rounded-md border border-amber-400/30 bg-amber-400/10 p-2 text-[10px] text-amber-200">
              Clip bloqueado: su audio está protegido. Desbloquéalo para editar o regenerar.
            </p>
          ) : null}
          <div>
            <label className={labelClass}>Texto</label>
            <textarea
              value={clip.text}
              disabled={Boolean(clip.locked)}
              onChange={(event) => onUpdateClip(clip.id, { text: event.target.value })}
              rows={5}
              className={`${inputClass} resize-y leading-relaxed`}
              placeholder="Escribe la línea de diálogo…"
            />
          </div>

          {isVoice ? (
            <>
              <div>
                <label className={labelClass}>Personaje</label>
                <select
                  value={clip.characterId ?? ''}
                  onChange={(event) => {
                    const next = project.characters.find((item) => item.id === event.target.value)
                    onUpdateClip(clip.id, {
                      characterId: event.target.value || null,
                      voice: next?.voice,
                      language: next?.language,
                      attitude: next?.attitude,
                      speed: next?.speed,
                    })
                  }}
                  className={inputClass}
                >
                  <option value="">Sin personaje</option>
                  {project.characters.map((item) => (
                    <option key={item.id} value={item.id}>{item.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className={labelClass}>Voz ZONOS3</label>
                <VoiceSelect
                  value={clip.voice ?? owner?.voice ?? ''}
                  onChange={(voice) => onUpdateClip(clip.id, { voice })}
                  voices={voices}
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className={labelClass}>Idioma</label>
                  <select
                    value={clip.language ?? 'es'}
                    onChange={(event) => onUpdateClip(clip.id, { language: event.target.value })}
                    className={inputClass}
                  >
                    {LANGUAGES.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
                  </select>
                </div>
                <div>
                  <label className={labelClass}>Actitud</label>
                  <select
                    value={clip.attitude ?? 'neutral'}
                    onChange={(event) => onUpdateClip(clip.id, { attitude: event.target.value })}
                    className={inputClass}
                  >
                    {ATTITUDES.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className={labelClass}>Velocidad · {clip.speed?.toFixed(2) ?? '1.00'}</label>
                  <input
                    type="range"
                    min={0.6}
                    max={1.4}
                    step={0.01}
                    value={clip.speed ?? 1}
                    onChange={(event) => onUpdateClip(clip.id, { speed: Number(event.target.value) })}
                    className="w-full accent-sky-400"
                  />
                </div>
                <div>
                  <label className={labelClass}>Semilla</label>
                  <input
                    type="number"
                    value={clip.seed ?? 42}
                    onChange={(event) => onUpdateClip(clip.id, { seed: Number(event.target.value) })}
                    className={inputClass}
                  />
                </div>
              </div>
            </>
          ) : null}

          <div className="rounded-lg border border-white/5 bg-white/[0.02] p-2">
            <p className="mb-2 text-[9px] uppercase tracking-widest text-slate-500">Tiempo y recorte</p>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className={labelClass}>Inicio (s)</label>
                <input
                  type="number"
                  step={0.01}
                  min={0}
                  value={clip.start}
                  onChange={(event) => onUpdateClip(clip.id, { start: Math.max(0, Number(event.target.value)) })}
                  className={inputClass}
                />
              </div>
              <div>
                <label className={labelClass}>Duración</label>
                <div className={`${inputClass} font-mono text-slate-400`}>{clip.duration.toFixed(2)} s</div>
              </div>
              <div>
                <label className={labelClass}>Recorte inicio</label>
                <input
                  type="number"
                  step={0.01}
                  min={0}
                  value={clip.trimStart}
                  onChange={(event) => onUpdateClip(clip.id, { trimStart: Math.max(0, Number(event.target.value)) })}
                  className={inputClass}
                />
              </div>
              <div>
                <label className={labelClass}>Recorte final</label>
                <input
                  type="number"
                  step={0.01}
                  min={0}
                  value={clip.trimEnd}
                  onChange={(event) => onUpdateClip(clip.id, { trimEnd: Math.max(0, Number(event.target.value)) })}
                  className={inputClass}
                />
              </div>
            </div>
            <p className="mt-1.5 font-mono text-[9px] text-slate-600">
              fuente {clip.sourceDuration.toFixed(2)} s · {formatTime(clip.start)} → {formatTime(clip.start + clip.duration)}
            </p>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className={labelClass}>Volumen · {Math.round(clip.volume * 100)}%</label>
              <input
                type="range"
                min={0}
                max={1.5}
                step={0.01}
                value={clip.volume}
                onChange={(event) => onUpdateClip(clip.id, { volume: Number(event.target.value) })}
                className="w-full accent-sky-400"
              />
            </div>
            <div>
              <label className={labelClass}>Fundido (s)</label>
              <div className="flex gap-1">
                <input
                  type="number"
                  step={0.05}
                  min={0}
                  value={clip.fadeIn}
                  onChange={(event) => onUpdateClip(clip.id, { fadeIn: Math.max(0, Number(event.target.value)) })}
                  className={inputClass}
                  title="Fundido de entrada"
                />
                <input
                  type="number"
                  step={0.05}
                  min={0}
                  value={clip.fadeOut}
                  onChange={(event) => onUpdateClip(clip.id, { fadeOut: Math.max(0, Number(event.target.value)) })}
                  className={inputClass}
                  title="Fundido de salida"
                />
              </div>
            </div>
          </div>

          {clip.error ? (
            <p className="rounded-md border border-rose-500/30 bg-rose-500/10 p-2 text-[10px] text-rose-300">{clip.error}</p>
          ) : null}
          {clip.audio ? (
            <div className="flex items-center gap-2 rounded-md border border-white/5 bg-white/[0.02] px-2 py-1.5">
              <span className="truncate font-mono text-[9px] text-slate-500">{clip.audio}</span>
              <label className={`ml-auto flex items-center gap-1 text-[9px] ${clip.locked ? 'cursor-not-allowed text-slate-600' : 'cursor-pointer text-slate-400 hover:text-slate-200'}`}>
                <Upload className="h-3 w-3" /> Reemplazar
                <input
                  type="file"
                  accept="audio/*"
                  disabled={Boolean(clip.locked)}
                  className="hidden"
                  onChange={(event) => {
                    const file = event.target.files?.[0]
                    if (file) onReplaceAudio(clip.id, file)
                    event.currentTarget.value = ''
                  }}
                />
              </label>
            </div>
          ) : null}

          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              disabled={generating || !clip.text.trim() || Boolean(clip.locked)}
              onClick={() => onGenerateClip(clip.id)}
              className="flex items-center justify-center gap-1.5 rounded-md bg-sky-500 px-2 py-1.5 text-[11px] font-semibold text-slate-950 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {generating ? 'Generando…' : clip.audio ? 'Regenerar' : 'Generar audio'}
            </button>
            <button
              type="button"
              onClick={() => onPreviewClip(clip)}
              className="flex items-center justify-center gap-1.5 rounded-md border border-white/10 px-2 py-1.5 text-[11px] text-slate-300 hover:bg-white/5"
            >
              <Play className="h-3.5 w-3.5" /> Escuchar
            </button>
          </div>
          <button
            type="button"
            disabled={Boolean(clip.locked) || playhead <= clip.start + 0.05 || playhead >= clip.start + clip.duration - 0.05}
            onClick={() => onSplitClip(clip.id, playhead)}
            className="flex w-full items-center justify-center gap-1.5 rounded-md border border-white/10 px-2 py-1.5 text-[10px] text-slate-300 hover:bg-white/5 disabled:cursor-not-allowed disabled:opacity-40"
            title="Divide el clip en la posición del cursor (tecla S)"
          >
            <Scissors className="h-3 w-3" /> Dividir en cursor ({formatTime(playhead)})
          </button>
          <TakesPanel
            key={clip.id}
            clip={clip}
            takes={takes}
            activeTakeId={activeTakeId}
            onSave={onSaveTake}
            onActivate={onActivateTake}
            onDelete={onDeleteTake}
          />
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              disabled={Boolean(clip.locked)}
              onClick={() => onDuplicateClip(clip)}
              className="flex items-center justify-center gap-1.5 rounded-md border border-white/10 px-2 py-1.5 text-[10px] text-slate-400 hover:bg-white/5 disabled:opacity-40"
            >
              <Copy className="h-3 w-3" /> Duplicar
            </button>
            <button
              type="button"
              disabled={Boolean(clip.locked)}
              onClick={() => onDeleteClip(clip.id)}
              className="flex items-center justify-center gap-1.5 rounded-md border border-rose-500/20 px-2 py-1.5 text-[10px] text-rose-300 hover:bg-rose-500/10 disabled:opacity-40"
            >
              <Trash2 className="h-3 w-3" /> Eliminar
            </button>
          </div>
        </div>
      </aside>
    )
  }

  if (character) {
    return (
      <aside className="studio-glass-strong flex w-[310px] shrink-0 flex-col border-l border-white/10">
        <div className="flex h-11 shrink-0 items-center gap-2 border-b border-white/10 px-3">
          <UserRound className="h-3.5 w-3.5 text-sky-400" />
          <span className="text-[11px] font-semibold text-slate-200">Personaje</span>
          <span className="ml-auto h-2 w-2 rounded-full" style={{ backgroundColor: character.color }} />
        </div>
        <div className="min-h-0 flex-1 space-y-3 overflow-y-auto p-3">
          <div>
            <label className={labelClass}>Nombre</label>
            <input
              value={character.name}
              onChange={(event) => onUpdateCharacter(character.id, { name: event.target.value })}
              className={inputClass}
            />
          </div>
          <div>
            <label className={labelClass}>Voz ZONOS3</label>
            <VoiceSelect
              value={character.voice}
              onChange={(voice) => onUpdateCharacter(character.id, { voice })}
              voices={voices}
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className={labelClass}>Idioma</label>
              <select
                value={character.language}
                onChange={(event) => onUpdateCharacter(character.id, { language: event.target.value })}
                className={inputClass}
              >
                {LANGUAGES.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
              </select>
            </div>
            <div>
              <label className={labelClass}>Actitud</label>
              <select
                value={character.attitude}
                onChange={(event) => onUpdateCharacter(character.id, { attitude: event.target.value })}
                className={inputClass}
              >
                {ATTITUDES.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
              </select>
            </div>
          </div>
          <div>
            <label className={labelClass}>Velocidad · {character.speed.toFixed(2)}</label>
            <input
              type="range"
              min={0.6}
              max={1.4}
              step={0.01}
              value={character.speed}
              onChange={(event) => onUpdateCharacter(character.id, { speed: Number(event.target.value) })}
              className="w-full accent-sky-400"
            />
          </div>
          <div>
            <label className={labelClass}>Color</label>
            <div className="flex flex-wrap gap-1.5">
              {COLORS.map((color) => (
                <button
                  key={color}
                  type="button"
                  onClick={() => onUpdateCharacter(character.id, { color })}
                  className={`h-6 w-6 rounded-full border-2 ${character.color === color ? 'border-white' : 'border-transparent'}`}
                  style={{ backgroundColor: color }}
                  title={color}
                />
              ))}
            </div>
          </div>
          <div>
            <label className={labelClass}>Notas de voz</label>
            <textarea
              value={character.notes ?? ''}
              onChange={(event) => onUpdateCharacter(character.id, { notes: event.target.value })}
              rows={3}
              className={`${inputClass} resize-y`}
              placeholder="Edad, acento, carácter…"
            />
          </div>
          <button
            type="button"
            onClick={() => onAddLineForCharacter(character.id)}
            className="flex w-full items-center justify-center gap-1.5 rounded-md bg-sky-500 px-2 py-1.5 text-[11px] font-semibold text-slate-950 hover:bg-sky-400"
          >
            <Plus className="h-3.5 w-3.5" /> Añadir línea
          </button>
          <button
            type="button"
            onClick={() => onDeleteCharacter(character.id)}
            className="flex w-full items-center justify-center gap-1.5 rounded-md border border-rose-500/20 px-2 py-1.5 text-[10px] text-rose-300 hover:bg-rose-500/10"
          >
            <Trash2 className="h-3 w-3" /> Eliminar personaje
          </button>
        </div>
      </aside>
    )
  }

  if (chapter) {
    const sorted = [...(project.chapters ?? [])].sort((a, b) => a.start - b.start)
    const index = sorted.findIndex((item) => item.id === chapter.id) + 1
    return (
      <aside className="studio-glass-strong flex w-[310px] shrink-0 flex-col border-l border-white/10">
        <div className="flex h-11 shrink-0 items-center gap-2 border-b border-white/10 px-3">
          <Bookmark className="h-3.5 w-3.5 text-amber-300" />
          <span className="text-[11px] font-semibold text-slate-200">Capítulo {index || ''}</span>
          <span className="ml-auto rounded bg-white/5 px-1.5 py-0.5 text-[9px] uppercase text-slate-500">Marcador</span>
        </div>
        <div className="min-h-0 flex-1 space-y-3 overflow-y-auto p-3">
          <div>
            <label className={labelClass}>Nombre</label>
            <input
              value={chapter.title}
              onChange={(event) => onUpdateChapter(chapter.id, { title: event.target.value })}
              className={inputClass}
              placeholder="Capítulo 1"
            />
          </div>
          <div>
            <label className={labelClass}>Inicio (s)</label>
            <input
              type="number"
              step={0.1}
              min={0}
              value={chapter.start}
              onChange={(event) => onUpdateChapter(chapter.id, { start: Math.max(0, Number(event.target.value)) })}
              className={inputClass}
            />
          </div>
          <p className="rounded-lg border border-white/5 bg-white/[0.02] p-2 text-[10px] leading-relaxed text-slate-400">
            Arrastra el marcador en la línea de tiempo para moverlo. Los capítulos se guardan en el proyecto y se usan al exportar el paquete.
          </p>
          <button
            type="button"
            onClick={() => onSeek(chapter.start)}
            className="flex w-full items-center justify-center gap-1.5 rounded-md border border-white/10 px-2 py-1.5 text-[11px] text-slate-300 hover:bg-white/5"
          >
            <SkipBack className="h-3.5 w-3.5" /> Ir al inicio del capítulo
          </button>
          <button
            type="button"
            onClick={() => onDeleteChapter(chapter.id)}
            className="flex w-full items-center justify-center gap-1.5 rounded-md border border-rose-500/20 px-2 py-1.5 text-[10px] text-rose-300 hover:bg-rose-500/10"
          >
            <Trash2 className="h-3 w-3" /> Eliminar capítulo
          </button>
        </div>
      </aside>
    )
  }

  const total = project.clips.reduce((max, item) => Math.max(max, item.start + item.duration), 0)
  const ready = project.clips.filter((item) => item.status === 'ready').length
  const ducking = { ...DEFAULT_DUCKING, ...(project.ducking ?? {}) }
  const compliance = { ...DEFAULT_COMPLIANCE, ...(project.compliance ?? {}) }
  return (
    <aside className="flex w-[310px] shrink-0 flex-col border-l border-white/10 bg-[#0d1118]">
      <div className="flex h-11 shrink-0 items-center gap-2 border-b border-white/10 px-3">
        <Sparkles className="h-3.5 w-3.5 text-sky-400" />
        <span className="text-[11px] font-semibold text-slate-200">Proyecto</span>
      </div>
      <div className="min-h-0 flex-1 space-y-3 overflow-y-auto p-3">
        <div className="grid grid-cols-2 gap-2">
          {[
            ['Líneas', project.clips.length],
            ['Personajes', project.characters.length],
            ['Con audio', ready],
            ['Duración', `${total.toFixed(0)} s`],
          ].map(([label, value]) => (
            <div key={String(label)} className="rounded-lg border border-white/5 bg-white/[0.02] p-2">
              <p className="text-[9px] uppercase tracking-widest text-slate-500">{label}</p>
              <p className="mt-0.5 text-lg font-semibold text-slate-100">{value}</p>
            </div>
          ))}
        </div>
        <div className="rounded-lg border border-white/5 bg-white/[0.02] p-2">
          <div className="mb-1.5 flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-200">
              <Music2 className="h-3.5 w-3.5 text-sky-400" /> Ducking de música
            </span>
            <label className="flex cursor-pointer items-center gap-1.5 text-[10px] text-slate-300">
              <input
                type="checkbox"
                checked={ducking.enabled}
                onChange={(event) => onUpdateDucking({ enabled: event.target.checked })}
                className="h-3.5 w-3.5 accent-sky-400"
              />
              {ducking.enabled ? 'Activo' : 'Inactivo'}
            </label>
          </div>
          <p className="mb-2 text-[10px] leading-relaxed text-slate-400">
            Baja la música cuando hay voz. Se aplica al renderizar.
          </p>
          <div className={`space-y-2 ${ducking.enabled ? '' : 'opacity-50'}`}>
            <div>
              <label className={labelClass}>Bajar música ({Math.abs(ducking.amountDb).toFixed(1)} dB)</label>
              <input
                type="range"
                min={-24}
                max={0}
                step={0.5}
                value={ducking.amountDb}
                disabled={!ducking.enabled}
                onChange={(event) => onUpdateDucking({ amountDb: Number(event.target.value) })}
                className="w-full accent-sky-400"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className={labelClass}>Ataque (ms)</label>
                <input
                  type="number"
                  min={5}
                  max={2000}
                  step={5}
                  value={ducking.attackMs}
                  disabled={!ducking.enabled}
                  onChange={(event) => onUpdateDucking({ attackMs: Number(event.target.value) })}
                  className={inputClass}
                />
              </div>
              <div>
                <label className={labelClass}>Liberación (ms)</label>
                <input
                  type="number"
                  min={20}
                  max={5000}
                  step={10}
                  value={ducking.releaseMs}
                  disabled={!ducking.enabled}
                  onChange={(event) => onUpdateDucking({ releaseMs: Number(event.target.value) })}
                  className={inputClass}
                />
              </div>
            </div>
            <div>
              <label className={labelClass}>Umbral de voz (dB)</label>
              <input
                type="number"
                min={-70}
                max={-10}
                step={1}
                value={ducking.thresholdDb}
                disabled={!ducking.enabled}
                onChange={(event) => onUpdateDucking({ thresholdDb: Number(event.target.value) })}
                className={inputClass}
              />
            </div>
          </div>
        </div>
        <div className="rounded-lg border border-white/5 bg-white/[0.02] p-2">
          <div className="mb-1.5 flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-200">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" /> Voz sintética y cumplimiento
            </span>
            <label className="flex cursor-pointer items-center gap-1.5 text-[10px] text-slate-300">
              <input
                type="checkbox"
                checked={compliance.enabled}
                onChange={(event) => onUpdateCompliance({ enabled: event.target.checked })}
                className="h-3.5 w-3.5 accent-emerald-400"
              />
              {compliance.enabled ? 'Aviso activo' : 'Sin aviso'}
            </label>
          </div>
          <p className="mb-2 text-[10px] leading-relaxed text-slate-400">
            Se añade a los metadatos y al paquete exportado.
          </p>
          <div className={`space-y-2 ${compliance.enabled ? '' : 'opacity-50'}`}>
            <div>
              <label className={labelClass}>Tipo de voz</label>
              <select
                value={compliance.voiceType}
                onChange={(event) => onUpdateCompliance({ voiceType: event.target.value as ComplianceSettings['voiceType'] })}
                className={inputClass}
              >
                <option value="synthetic">Voz sintética</option>
                <option value="cloned">Voz clonada</option>
              </select>
            </div>
            <div>
              <label className={labelClass}>Aviso</label>
              <textarea
                value={compliance.disclosure}
                onChange={(event) => onUpdateCompliance({ disclosure: event.target.value })}
                rows={3}
                className={`${inputClass} resize-y leading-relaxed`}
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className={labelClass}>Autor</label>
                <input
                  value={compliance.author}
                  onChange={(event) => onUpdateCompliance({ author: event.target.value })}
                  className={inputClass}
                />
              </div>
              <div>
                <label className={labelClass}>Editorial</label>
                <input
                  value={compliance.publisher}
                  onChange={(event) => onUpdateCompliance({ publisher: event.target.value })}
                  className={inputClass}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className={labelClass}>Derechos</label>
                <input
                  value={compliance.rights}
                  onChange={(event) => onUpdateCompliance({ rights: event.target.value })}
                  className={inputClass}
                />
              </div>
              <div>
                <label className={labelClass}>Contacto</label>
                <input
                  value={compliance.contact}
                  onChange={(event) => onUpdateCompliance({ contact: event.target.value })}
                  className={inputClass}
                />
              </div>
            </div>
          </div>
        </div>
        <div className="rounded-lg border border-white/5 bg-white/[0.02] p-2 text-[10px] leading-relaxed text-slate-400">
          <p className="mb-1 font-semibold text-slate-200">Cómo funciona</p>
          <p>1. Selecciona una línea en el guion o en la línea de tiempo.</p>
          <p>2. Elige personaje, voz, idioma y actitud.</p>
          <p>3. Genera el audio con ZONOS3.</p>
          <p>4. Arrastra el clip y recorta los bordes.</p>
          <p>5. Renderiza la mezcla final a WAV.</p>
        </div>
        <div className="rounded-lg border border-sky-500/20 bg-sky-500/5 p-2 text-[10px] leading-relaxed text-slate-400">
          <p className="mb-1 font-semibold text-sky-300">Canal para agentes</p>
          <p>CLI: <code className="text-slate-300">python studio/cli.py --help</code></p>
          <p>MCP: <code className="text-slate-300">python studio/cli.py mcp</code></p>
          <p className="mt-1 text-slate-500">El agente puede listar voces, crear líneas, generar y renderizar.</p>
        </div>
      </div>
    </aside>
  )
}
