import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Loader2, Pause, Play, X } from 'lucide-react'
import { audioUrl, studioApi } from '../api'
import type { ReaderLine, StudioReaderResponse } from '../types'

interface ReaderModalProps {
  open: boolean
  projectId: string | null
  onClose: () => void
  onEdit: (id:string)=>void
  initialId:string|null
}

const EMOTION_EMOJI: Record<string, string> = {
  neutral: '😐',
  narracion: '📖',
  alegre: '😊',
  emocionado: '😆',
  serio: '🧐',
  triste: '😢',
  suspenso: '😶',
  miedo: '😨',
  enojado: '😠',
  susurro: '🤫',
  pensamiento: '💭',
}

const TYPE_LABEL: Record<string, string> = {
  dialogue: 'Diálogo',
  narration: 'Narración',
  thought: 'Pensamiento',
}

function formatTime(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds || 0))
  const mins = Math.floor(total / 60)
  const secs = total % 60
  return `${mins}:${secs.toString().padStart(2, '0')}`
}

export function ReaderModal({ open, projectId, onClose, onEdit, initialId }: ReaderModalProps) {
  const [data, setData] = useState<StudioReaderResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [activeIndex, setActiveIndex] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [time, setTime] = useState(0)
  const [scrollTick, setScrollTick] = useState(0)
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const lineRefs = useRef<Record<string, HTMLDivElement | null>>({})
  const lines = useMemo(() => data?.lines ?? [], [data])
  const usingMix = Boolean(data?.mix?.filename)
  const linesRef = useRef<ReaderLine[]>([])
  const activeRef = useRef(0)
  useEffect(() => {
    linesRef.current = lines
    activeRef.current = activeIndex
  }, [lines, activeIndex])

  const totalDuration = useMemo(() => {
    if (data?.mix?.duration) return data.mix.duration
    return data?.duration ?? lines.reduce((max, line) => Math.max(max, line.end), 0)
  }, [data, lines])

  const indexAtTime = useCallback((value: number, source: ReaderLine[]) => {
    if (source.length === 0) return 0
    let found = 0
    for (let index = 0; index < source.length; index += 1) {
      if (value + 0.05 >= source[index].start) found = index
      else break
    }
    return found
  }, [])

  useEffect(() => {
    if (!open || !projectId) return
    let cancelled = false
    studioApi.reader(projectId)
      .then((response) => {
        if (cancelled) return
        setData(response)
        const index = Math.max(0,response.lines.findIndex(c=>c.id===initialId))
        setActiveIndex(index)
        setTime(response.lines[index]?.start??0)
        requestAnimationFrame(()=>lineRefs.current[initialId??'']?.scrollIntoView({block:'center'}))
      })
      .catch((err) => {
        if (cancelled) return
        setError(err instanceof Error ? err.message : 'No se pudo cargar el lector')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [open, projectId, initialId])

  const playLine = useCallback(async (index: number, autoplay = true) => {
    const source = linesRef.current
    const line = source[index]
    if (!line) return
    setActiveIndex(index)
    setScrollTick((value) => value + 1)
    const audio = audioRef.current
    if (!audio) return
    if (usingMix || data?.mix) {
      const target = Math.max(0, line.start + 0.02)
      try {
        audio.currentTime = target
      } catch {
        // metadata not ready yet
      }
      setTime(line.start)
      if (autoplay) {
        try {
          await audio.play()
          setPlaying(true)
        } catch {
          setPlaying(false)
        }
      }
    } else {
      if (!line.audio) return
      audio.src = audioUrl(line.audio)
      setTime(line.start)
      if (autoplay) {
        try {
          await audio.play()
          setPlaying(true)
        } catch {
          setPlaying(false)
        }
      }
    }
  }, [data?.mix, usingMix])

  const togglePlay = useCallback(() => {
    const audio = audioRef.current
    if (!audio) return
    if (playing) {
      audio.pause()
      setPlaying(false)
      return
    }
    const source = linesRef.current
    if (usingMix) {
      if (source.length === 0) return
      if (audio.currentTime >= totalDuration - 0.15) {
        audio.currentTime = 0
      }
      void audio.play().then(() => setPlaying(true)).catch(() => setPlaying(false))
    } else {
      const current = source[activeRef.current]
      if (current?.audio && audio.getAttribute("src") !== audioUrl(current.audio)) {
        void playLine(activeRef.current, true)
      } else {
        void audio.play().then(() => setPlaying(true)).catch(() => setPlaying(false))
      }
    }
  }, [playLine, playing, totalDuration, usingMix])

  const stepLine = useCallback((delta: number) => {
    const source = linesRef.current
    if (source.length === 0) return
    const next = Math.max(0, Math.min(source.length - 1, activeRef.current + delta))
    void playLine(next, true)
  }, [playLine])

  useEffect(() => {
    if (!open) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault()
        onClose()
      } else if (event.code === 'Space') {
        const target = event.target as HTMLElement | null
        if (target?.tagName === 'INPUT' || target?.tagName === 'BUTTON') return
        event.preventDefault()
        togglePlay()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose, togglePlay])

  useEffect(() => {
    if (!open || !playing) return
    const line = lines[activeIndex]
    if (!line) return
    const node = lineRefs.current[line.id]
    node?.scrollIntoView({ block: 'center', behavior: 'smooth' })
  }, [activeIndex, open, playing, scrollTick, lines])

  if (!open) return null

  const progress = usingMix && totalDuration > 0
    ? Math.min(100, (time / totalDuration) * 100)
    : lines.length > 0 ? ((activeIndex + 0.5) / lines.length) * 100 : 0

  return (
    <div
      className="studio-overlay fixed inset-0 z-[70] flex items-center justify-center bg-black/80 p-3 backdrop-blur-md"
      onClick={onClose}
    >
      <div
        className="studio-glass-strong studio-modal flex h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="shrink-0 border-b border-white/10 px-5 py-3">
          <div className="flex items-start gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-violet-400 to-sky-400 text-slate-950">
              <span className="text-lg">📖</span>
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-[10px] font-medium uppercase tracking-[0.22em] text-violet-300">
                Lector sincronizado
              </p>
              <h2 className="truncate text-base font-semibold text-white">
                {data?.title ?? 'Cargando guion…'}
              </h2>
              {data ? (
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                  {data.characters.map((character) => (
                    <span
                      key={character.id}
                      className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.04] px-2 py-0.5 text-[10px] text-slate-300"
                    >
                      <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: character.color }} />
                      {character.name}
                    </span>
                  ))}
                  <span className="text-[10px] text-slate-500">
                    {lines.length} líneas · {formatTime(totalDuration)}
                  </span>
                </div>
              ) : null}
            </div>
            <button type="button" disabled={!lines[activeIndex]} className="rounded-lg bg-sky-400/15 px-3 py-2 text-xs text-sky-200" onClick={()=>onEdit(lines[activeIndex].id)}>Editar frase</button>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-white/10 p-1.5 text-slate-400 hover:bg-white/10 hover:text-white"
              title="Cerrar lector (Esc)"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="mt-3 flex items-center gap-2.5">
            <button
              type="button"
              onClick={togglePlay}
              disabled={!data || lines.length === 0}
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-sky-400 text-slate-950 shadow-[0_0_24px_-4px_rgba(56,189,248,0.8)] hover:bg-sky-300 disabled:opacity-40"
              title={playing ? 'Pausa (Espacio)' : 'Reproducir (Espacio)'}
            >
              {playing ? <Pause className="h-4 w-4" /> : <Play className="ml-0.5 h-4 w-4" />}
            </button>
            <button
              type="button"
              onClick={() => stepLine(-1)}
              disabled={!data || lines.length === 0}
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-white/10 text-slate-300 hover:bg-white/10 disabled:opacity-35"
              title="Línea anterior"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={() => stepLine(1)}
              disabled={!data || lines.length === 0}
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-white/10 text-slate-300 hover:bg-white/10 disabled:opacity-35"
              title="Línea siguiente"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
            <span className="w-10 shrink-0 text-right font-mono text-[10px] text-slate-400">
              {formatTime(usingMix ? time : lines[activeIndex]?.start ?? 0)}
            </span>
            <div className="relative h-2 min-w-0 flex-1 overflow-hidden rounded-full bg-white/10">
              <div
                className="absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-sky-400 via-violet-400 to-fuchsia-400 transition-[width] duration-150"
                style={{ width: `${progress}%` }}
              />
              {usingMix ? (
                <input
                  type="range"
                  min={0}
                  max={Math.max(1, totalDuration)}
                  step={0.1}
                  value={Math.min(time, totalDuration)}
                  onChange={(event) => {
                    const value = Number(event.target.value)
                    const audio = audioRef.current
                    if (audio) {
                      try {
                        audio.currentTime = value
                      } catch {
                        // metadata not ready yet
                      }
                    }
                    setTime(value)
                    setActiveIndex(indexAtTime(value, linesRef.current))
                  }}
                  className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
                  aria-label="Posición de reproducción"
                />
              ) : null}
            </div>
            <span className="w-10 shrink-0 font-mono text-[10px] text-slate-500">
              {formatTime(totalDuration)}
            </span>
          </div>
          {!usingMix && data && lines.length > 0 ? (
            <p className="mt-1.5 text-[10px] text-amber-300/80">
              Sin mezcla renderizada: el lector reproduce las líneas en orden. Usa «Renderizar» para sincronizar por tiempo.
            </p>
          ) : null}
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5 sm:px-10">
          {loading ? (
            <div className="flex h-full items-center justify-center gap-2 text-xs text-slate-400">
              <Loader2 className="h-4 w-4 animate-spin text-violet-300" /> Cargando guion…
            </div>
          ) : null}
          {error ? (
            <div className="mx-auto mt-10 max-w-md rounded-xl border border-rose-400/30 bg-rose-400/10 p-4 text-center text-xs text-rose-200">
              {error}
            </div>
          ) : null}
          {!loading && !error && data && lines.length === 0 ? (
            <div className="mx-auto mt-10 max-w-md rounded-xl border border-white/10 bg-white/[0.03] p-5 text-center text-xs text-slate-400">
              Este proyecto no tiene líneas de voz todavía. Añade texto y genera el audio para verlo en el lector.
            </div>
          ) : null}
          {!loading && !error && data && lines.length > 0 ? (
            <div className="mx-auto max-w-3xl space-y-3">
              {lines.map((line, index) => {
                const active = index === activeIndex
                const finished = index < activeIndex
                return (
                  <div
                    key={line.id}
                    ref={(node) => {
                      lineRefs.current[line.id] = node
                    }}
                    onClick={() => void playLine(index, true)}
                    className={`studio-reader-line cursor-pointer rounded-xl px-4 py-3 ${
                      active ? 'studio-reader-line-active' : ''
                    } ${finished ? 'opacity-60' : ''}`}
                    style={{ borderLeftColor: line.speakerColor }}
                  >
                    <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
                      <span
                        className="inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-semibold"
                        style={{
                          color: line.speakerColor,
                          borderColor: `${line.speakerColor}66`,
                          backgroundColor: `${line.speakerColor}18`,
                        }}
                      >
                        <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: line.speakerColor }} />
                        {line.speaker}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded-full border border-white/10 bg-white/[0.04] px-2 py-0.5 text-[10px] text-slate-300">
                        <span>{EMOTION_EMOJI[line.emotion] ?? '🎙️'}</span>
                        {line.emotionLabel}
                      </span>
                      <span className="rounded-full border border-white/5 bg-white/[0.02] px-1.5 py-0.5 text-[9px] uppercase tracking-wider text-slate-500">
                        {TYPE_LABEL[line.type] ?? line.type}
                      </span>
                      <span className="ml-auto shrink-0 font-mono text-[9px] text-slate-600">
                        {formatTime(line.start)}
                      </span>
                    </div>
                    <p
                      className={`studio-reader-text text-[15px] leading-7 sm:text-base sm:leading-8 ${
                        active ? 'text-white' : 'text-slate-300'
                      }`}
                    >
                      {line.text}
                    </p>
                  </div>
                )
              })}
            </div>
          ) : null}
        </div>

        <audio
          ref={audioRef}
          src={usingMix && data?.mix ? audioUrl(data.mix.filename) : undefined}
          preload="metadata"
          className="hidden"
          onTimeUpdate={(event) => {
            if (!usingMix) return
            const value = event.currentTarget.currentTime
            setTime(value)
            setActiveIndex(indexAtTime(value, linesRef.current))
          }}
          onLoadedMetadata={(event) => {
            if (usingMix && totalDuration > 0) event.currentTarget.currentTime=lines[activeIndex]?.start??0
            if (usingMix && totalDuration <= 0) {
              setTime(0)
              event.currentTarget.currentTime = 0
            }
          }}
          onPlay={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
          onEnded={() => {
            if (usingMix) {
              setPlaying(false)
              return
            }
            const next = activeRef.current + 1
            if (next < linesRef.current.length) {
              void playLine(next, true)
            } else {
              setPlaying(false)
            }
          }}
        />
      </div>
    </div>
  )
}
