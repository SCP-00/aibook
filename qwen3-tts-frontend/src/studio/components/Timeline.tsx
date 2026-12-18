import { useRef, useState, type PointerEvent as ReactPointerEvent } from 'react'
import {
  AlertTriangle,
  Bookmark,
  BookmarkPlus,
  GripVertical,
  Loader2,
  Mic2,
  Music2,
  Pause,
  Play,
  Plus,
  Square,
  Upload,
  Volume2,
  VolumeX,
  Waves,
  Zap,
} from 'lucide-react'
import { formatShort, formatTime, snap } from '../audio'
import type { StudioChapter, StudioClip, StudioProject, StudioTrack } from '../types'
import { TRACK_HEIGHT } from '../types'
import { Waveform } from './Waveform'

interface TimelineProps {
  project: StudioProject
  selectedClipId: string | null
  onSelectClip: (id: string | null) => void
  onUpdateClip: (clipId: string, fields: Partial<StudioClip>) => void
  onUpdateTrack: (trackId: string, fields: Partial<StudioTrack>) => void
  onAddLine: (trackId: string, start?: number) => void
  onUpload: (trackId: string, file: File, start: number) => void
  onGenerate: (clipId: string) => void
  generatingIds: Set<string>
  position: number
  total: number
  isPlaying: boolean
  onTogglePlay: () => void
  onStop: () => void
  onSeek: (value: number) => void
  pps: number
  onPps: (value: number) => void
  onClipDragStart?: (clipId: string) => void
  onClipDragEnd?: () => void
  selectedChapterId: string | null
  onSelectChapter: (id: string | null) => void
  onAddChapter: (at: number) => void
  onUpdateChapter: (id: string, fields: Partial<StudioChapter>) => void
}

const HEADER_WIDTH = 152

const TRACK_ICONS = {
  voice: Mic2,
  ambience: Waves,
  music: Music2,
  sfx: Zap,
}

const STATUS_COLORS: Record<string, string> = {
  ready: 'bg-emerald-400',
  stale: 'bg-amber-400',
  error: 'bg-rose-400',
  generating: 'bg-sky-400 animate-pulse',
  idle: 'bg-slate-500',
}

interface DragState {
  clipId: string
  mode: 'move' | 'left' | 'right'
  startX: number
  origStart: number
  origTrimStart: number
  origTrimEnd: number
  sourceDuration: number
}

export function Timeline({
  project,
  selectedClipId,
  onSelectClip,
  onUpdateClip,
  onUpdateTrack,
  onAddLine,
  onUpload,
  onGenerate,
  generatingIds,
  position,
  total,
  isPlaying,
  onTogglePlay,
  onStop,
  onSeek,
  pps,
  onPps,
  onClipDragStart,
  onClipDragEnd,
  selectedChapterId,
  onSelectChapter,
  onAddChapter,
  onUpdateChapter,
}: TimelineProps) {
  const dragRef = useRef<DragState | null>(null)
  const chapterDragRef = useRef<{ id: string; startX: number; origStart: number } | null>(null)
  const chapterMovedRef = useRef(false)
  const [dragPreview, setDragPreview] = useState<{ clipId: string; label: string } | null>(null)
  const contentWidth = Math.max(900, (total + 6) * pps)
  const step = pps >= 140 ? 1 : pps >= 70 ? 2 : pps >= 35 ? 5 : 10
  const ticks: number[] = []
  for (let value = 0; value <= total + 10; value += step) ticks.push(value)
  const characters = new Map(project.characters.map((character) => [character.id, character]))
  const chapters = [...(project.chapters ?? [])].sort((a, b) => a.start - b.start)

  const beginDrag = (event: ReactPointerEvent, clip: StudioClip, mode: DragState['mode']) => {
    event.stopPropagation()
    event.preventDefault()
    onSelectClip(clip.id)
    onSelectChapter(null)
    ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
    dragRef.current = {
      clipId: clip.id,
      mode,
      startX: event.clientX,
      origStart: clip.start,
      origTrimStart: clip.trimStart,
      origTrimEnd: clip.trimEnd,
      sourceDuration: clip.sourceDuration,
    }
  }

  const moveDrag = (event: ReactPointerEvent) => {
    const drag = dragRef.current
    if (!drag) return
    const delta = (event.clientX - drag.startX) / pps
    if (drag.mode === 'move') {
      const start = Math.max(0, snap(drag.origStart + delta))
      onUpdateClip(drag.clipId, { start })
      setDragPreview({ clipId: drag.clipId, label: `Inicio ${formatTime(start)} · mover` })
      return
    }
    if (drag.mode === 'right') {
      const trimEnd = Math.max(0, Math.min(
        drag.sourceDuration - drag.origTrimStart - 0.1,
        snap(drag.origTrimEnd - delta),
      ))
      onUpdateClip(drag.clipId, { trimEnd })
      const duration = Math.max(0.05, drag.sourceDuration - drag.origTrimStart - trimEnd)
      setDragPreview({ clipId: drag.clipId, label: `Fin ${formatTime(drag.origStart + duration)} · ${duration.toFixed(2)} s` })
      return
    }
    let trimStart = Math.max(0, Math.min(
      drag.sourceDuration - drag.origTrimEnd - 0.1,
      snap(drag.origTrimStart + delta),
    ))
    const start = Math.max(0, drag.origStart + (trimStart - drag.origTrimStart))
    if (start === 0 && drag.origStart + (trimStart - drag.origTrimStart) < 0) {
      trimStart = Math.max(0, drag.origTrimStart - drag.origStart)
    }
    onUpdateClip(drag.clipId, { trimStart, start })
    const duration = Math.max(0.05, drag.sourceDuration - trimStart - drag.origTrimEnd)
    setDragPreview({ clipId: drag.clipId, label: `Inicio ${formatTime(start)} · ${duration.toFixed(2)} s` })
  }

  const endDrag = (event: ReactPointerEvent) => {
    dragRef.current = null
    setDragPreview(null)
    try {
      ;(event.currentTarget as HTMLElement).releasePointerCapture(event.pointerId)
    } catch {
      // pointer already released
    }
  }

  const beginChapterDrag = (event: ReactPointerEvent, chapter: StudioChapter) => {
    event.stopPropagation()
    event.preventDefault()
    onSelectClip(null)
    onSelectChapter(chapter.id)
    chapterMovedRef.current = false
    ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
    chapterDragRef.current = { id: chapter.id, startX: event.clientX, origStart: chapter.start }
  }

  const moveChapterDrag = (event: ReactPointerEvent) => {
    const drag = chapterDragRef.current
    if (!drag) return
    const delta = (event.clientX - drag.startX) / pps
    if (Math.abs(delta) > 0.01) chapterMovedRef.current = true
    onUpdateChapter(drag.id, { start: Math.max(0, snap(drag.origStart + delta, 0.1)) })
  }

  const endChapterDrag = (event: ReactPointerEvent) => {
    if (!chapterDragRef.current) return
    chapterDragRef.current = null
    try {
      ;(event.currentTarget as HTMLElement).releasePointerCapture(event.pointerId)
    } catch {
      // pointer already released
    }
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col bg-[#0a0d13]/60">
      <div className="studio-glass-bar z-10 flex h-11 shrink-0 items-center gap-2 px-3">
        <button
          type="button"
          onClick={onTogglePlay}
          className="flex h-8 w-8 items-center justify-center rounded-md bg-sky-500 text-slate-950 transition hover:bg-sky-400"
          title={isPlaying ? 'Pausa' : 'Reproducir'}
        >
          {isPlaying ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
        </button>
        <button
          type="button"
          onClick={onStop}
          className="flex h-8 w-8 items-center justify-center rounded-md border border-white/10 text-slate-300 transition hover:bg-white/5"
          title="Detener"
        >
          <Square className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={() => onAddChapter(position)}
          className="flex h-8 items-center gap-1 rounded-md border border-amber-300/25 px-2 text-[11px] text-amber-200 hover:bg-amber-400/10"
          title="Marcar un capítulo en la posición del cursor"
        >
          <BookmarkPlus className="h-3.5 w-3.5" /> Capítulo
        </button>
        <div className="ml-2 font-mono text-sm tabular-nums text-slate-200">
          {formatShort(position)} <span className="text-slate-600">/</span> {formatShort(total)}
        </div>
        <div className="ml-auto flex items-center gap-2 text-[11px] text-slate-500">
          <span>Zoom</span>
          <input
            type="range"
            min={18}
            max={220}
            step={1}
            value={pps}
            onChange={(event) => onPps(Number(event.target.value))}
            className="w-28 accent-sky-400"
          />
          <span className="w-10 text-right font-mono">{Math.round(pps)} px/s</span>
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-auto">
        <div className="relative" style={{ width: HEADER_WIDTH + contentWidth }}>
          <div className="sticky top-0 z-20 flex h-8 border-b border-white/10 bg-[#0f131b]">
            <div className="sticky left-0 z-30 flex w-[152px] shrink-0 items-center border-r border-white/10 bg-[#0f131b] px-3 text-[10px] uppercase tracking-widest text-slate-500">
              Pistas
            </div>
            <div
              className="relative flex-1 cursor-crosshair"
              onPointerDown={(event) => {
                const rect = event.currentTarget.getBoundingClientRect()
                onSeek(Math.max(0, (event.clientX - rect.left) / pps))
              }}
            >
              {ticks.map((tick) => (
                <div key={tick} className="absolute top-0 h-full border-l border-white/10" style={{ left: tick * pps }}>
                  <span className="absolute left-1 top-1 font-mono text-[10px] text-slate-500">{formatShort(tick)}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="flex h-9 border-b border-white/10 bg-amber-400/[0.03]">
            <div className="sticky left-0 z-10 flex w-[152px] shrink-0 items-center gap-1.5 border-r border-white/10 bg-[#0f131b] px-3 text-[10px] uppercase tracking-widest text-slate-500">
              <Bookmark className="h-3 w-3 text-amber-300" /> Capítulos
            </div>
            <div
              className="relative cursor-crosshair"
              style={{ width: contentWidth }}
              onPointerDown={(event) => {
                if ((event.target as HTMLElement).closest('[data-chapter-marker]')) return
                const rect = event.currentTarget.getBoundingClientRect()
                onSeek(Math.max(0, (event.clientX - rect.left) / pps))
              }}
            >
              {ticks.map((tick) => (
                <div key={tick} className="absolute top-0 h-full border-l border-white/5" style={{ left: tick * pps }} />
              ))}
              {chapters.map((chapter, index) => {
                const selected = chapter.id === selectedChapterId
                return (
                  <div
                    key={chapter.id}
                    data-chapter-marker
                    className={`absolute top-1 z-20 flex h-6 max-w-[180px] cursor-ew-resize select-none items-center gap-1 rounded-md border px-1.5 text-[10px] shadow-md ${
                      selected
                        ? 'border-amber-300/80 bg-amber-400/25 text-amber-50'
                        : 'border-amber-300/30 bg-amber-400/10 text-amber-200 hover:bg-amber-400/20'
                    }`}
                    style={{ left: chapter.start * pps }}
                    title={`${chapter.title} · ${formatTime(chapter.start)} (arrastra para mover)`}
                    onPointerDown={(event) => beginChapterDrag(event, chapter)}
                    onPointerMove={moveChapterDrag}
                    onPointerUp={endChapterDrag}
                    onPointerCancel={endChapterDrag}
                    onClick={(event) => {
                      event.stopPropagation()
                      if (chapterMovedRef.current) {
                        chapterMovedRef.current = false
                        return
                      }
                      onSelectChapter(chapter.id)
                      onSeek(chapter.start)
                    }}
                  >
                    <Bookmark className="h-3 w-3 shrink-0" />
                    <span className="truncate">{index + 1}. {chapter.title}</span>
                  </div>
                )
              })}
            </div>
          </div>

          {project.tracks.map((track) => {
            const Icon = TRACK_ICONS[track.kind] ?? Mic2
            const clips = project.clips.filter((clip) => clip.trackId === track.id)
            return (
              <div key={track.id} className="flex border-b border-white/5">
                <div className="sticky left-0 z-10 w-[152px] shrink-0 border-r border-white/10 bg-[#0f131b] px-2 py-2">
                  <div className="flex items-center gap-1.5">
                    <Icon className="h-3.5 w-3.5" style={{ color: track.color }} />
                    <span className="truncate text-xs font-medium text-slate-200">{track.name}</span>
                    <button
                      type="button"
                      onClick={() => onUpdateTrack(track.id, { muted: !track.muted })}
                      className="ml-auto text-slate-500 hover:text-slate-200"
                      title={track.muted ? 'Activar pista' : 'Silenciar pista'}
                    >
                      {track.muted ? <VolumeX className="h-3.5 w-3.5 text-rose-400" /> : <Volume2 className="h-3.5 w-3.5" />}
                    </button>
                  </div>
                  <div className="mt-2 flex items-center gap-1">
                    <input
                      type="range"
                      min={0}
                      max={1.5}
                      step={0.01}
                      value={track.volume}
                      onChange={(event) => onUpdateTrack(track.id, { volume: Number(event.target.value) })}
                      className="w-full accent-sky-400"
                      title={`Volumen ${Math.round(track.volume * 100)}%`}
                    />
                  </div>
                  <div className="mt-1 flex items-center gap-1">
                    {track.kind === 'voice' ? (
                      <button
                        type="button"
                        onClick={() => onAddLine(track.id, position)}
                        className="flex items-center gap-1 rounded border border-white/10 px-1.5 py-0.5 text-[10px] text-slate-300 hover:bg-white/5"
                      >
                        <Plus className="h-3 w-3" /> Línea
                      </button>
                    ) : null}
                    <label className="ml-auto flex cursor-pointer items-center gap-1 rounded border border-white/10 px-1.5 py-0.5 text-[10px] text-slate-400 hover:bg-white/5">
                      <Upload className="h-3 w-3" />
                      <input
                        type="file"
                        accept="audio/*"
                        className="hidden"
                        onChange={(event) => {
                          const file = event.target.files?.[0]
                          if (file) onUpload(track.id, file, position)
                          event.currentTarget.value = ''
                        }}
                      />
                    </label>
                  </div>
                </div>

                <div
                  className="relative"
                  style={{ width: contentWidth, height: TRACK_HEIGHT }}
                  onDoubleClick={(event) => {
                    if (track.kind !== 'voice') return
                    const rect = event.currentTarget.getBoundingClientRect()
                    onAddLine(track.id, Math.max(0, (event.clientX - rect.left) / pps))
                  }}
                  onPointerDown={() => {
                    onSelectClip(null)
                    onSelectChapter(null)
                  }}
                >
                  {ticks.map((tick) => (
                    <div key={tick} className="absolute top-0 h-full border-l border-white/5" style={{ left: tick * pps }} />
                  ))}
                  {chapters.map((chapter) => (
                    <div
                      key={`chapter-line-${chapter.id}`}
                      className="pointer-events-none absolute bottom-0 top-0 z-0 w-px bg-amber-300/20"
                      style={{ left: chapter.start * pps }}
                    />
                  ))}
                  {clips.map((clip) => {
                    const character = clip.characterId ? characters.get(clip.characterId) : undefined
                    const color = character?.color ?? track.color ?? '#38bdf8'
                    const selected = clip.id === selectedClipId
                    const generating = generatingIds.has(clip.id) || clip.status === 'generating'
                    return (
                      <div
                        key={clip.id}
                        className={`group absolute top-2 overflow-hidden rounded-lg border text-left shadow-lg ${
                          dragPreview?.clipId === clip.id ? 'studio-clip-dragging' : 'studio-clip'
                        } ${
                          selected ? 'border-white ring-1 ring-white/70' : 'border-black/40 hover:border-white/40'
                        }`}
                        style={{
                          left: clip.start * pps,
                          width: Math.max(18, clip.duration * pps),
                          height: TRACK_HEIGHT - 16,
                          backgroundColor: `${color}26`,
                        }}
                        onPointerDown={(event) => beginDrag(event, clip, 'move')}
                        onPointerMove={moveDrag}
                        onPointerUp={endDrag}
                        onPointerCancel={endDrag}
                        onDoubleClick={(event) => {
                          event.stopPropagation()
                          onGenerate(clip.id)
                        }}
                        title={`${character?.name ?? 'Clip'}: ${clip.text}`}
                      >
                        <div className="absolute inset-x-0 top-0 z-10 flex items-center gap-1 px-1.5 py-1">
                          <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${STATUS_COLORS[clip.status] ?? 'bg-slate-500'}`} />
                          <span className="truncate text-[10px] font-semibold" style={{ color }}>
                            {character?.name ?? clip.type}
                          </span>
                          {generating ? <Loader2 className="ml-1 h-3 w-3 shrink-0 animate-spin text-sky-300" /> : null}
                          {clip.status === 'error' ? <AlertTriangle className="ml-1 h-3 w-3 shrink-0 text-rose-300" /> : null}
                          <div
                            draggable
                            onPointerDown={(event) => event.stopPropagation()}
                            onDragStart={(event) => {
                              event.stopPropagation()
                              event.dataTransfer.effectAllowed = 'move'
                              event.dataTransfer.setData('text/aibook-clip', clip.id)
                              onClipDragStart?.(clip.id)
                            }}
                            onDragEnd={() => onClipDragEnd?.()}
                            className="ml-auto cursor-grab rounded p-0.5 text-slate-400 opacity-0 transition hover:bg-white/10 hover:text-slate-100 group-hover:opacity-100 active:cursor-grabbing"
                            title="Arrastra a otra pestaña de proyecto (Alt = copiar)"
                          >
                            <GripVertical className="h-3 w-3" />
                          </div>
                        </div>
                        {dragPreview?.clipId === clip.id ? (
                          <div className="pointer-events-none absolute left-1/2 top-1/2 z-30 -translate-x-1/2 -translate-y-1/2 whitespace-nowrap rounded-full border border-sky-300/40 bg-[#0b1220]/90 px-2 py-0.5 text-[9px] font-medium text-sky-200 shadow-lg">
                            {dragPreview.label}
                          </div>
                        ) : null}
                        <div className="absolute inset-x-0 bottom-0 top-5">
                          <Waveform
                            peaks={clip.peaks}
                            trimStart={clip.trimStart}
                            trimEnd={clip.trimEnd}
                            sourceDuration={clip.sourceDuration}
                            color={color}
                            height={TRACK_HEIGHT - 34}
                          />
                        </div>
                        <div className="absolute inset-x-0 bottom-0 truncate bg-black/35 px-1.5 py-0.5 text-[9px] text-slate-200/90">
                          {clip.text || 'Sin texto'}
                        </div>
                        <div
                          className="absolute inset-y-0 left-0 z-20 w-1.5 cursor-ew-resize bg-white/0 hover:bg-white/30"
                          onPointerDown={(event) => beginDrag(event, clip, 'left')}
                          onPointerMove={moveDrag}
                          onPointerUp={endDrag}
                          onPointerCancel={endDrag}
                        />
                        <div
                          className="absolute inset-y-0 right-0 z-20 w-1.5 cursor-ew-resize bg-white/0 hover:bg-white/30"
                          onPointerDown={(event) => beginDrag(event, clip, 'right')}
                          onPointerMove={moveDrag}
                          onPointerUp={endDrag}
                          onPointerCancel={endDrag}
                        />
                      </div>
                    )
                  })}
                </div>
              </div>
            )
          })}

          <div
            className="pointer-events-none absolute bottom-0 top-0 z-30 w-px bg-rose-400"
            style={{ left: HEADER_WIDTH + position * pps }}
          >
            <div className="absolute -left-1.5 top-0 h-3 w-3 rotate-45 bg-rose-400" />
          </div>
        </div>
      </div>
    </div>
  )
}
