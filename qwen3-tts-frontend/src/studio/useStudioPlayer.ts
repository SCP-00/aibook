import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { toast } from 'sonner'
import { audioUrl } from './api'
import type { StudioProject } from './types'

export function useStudioPlayer(project: StudioProject | null) {
  const [isPlaying, setIsPlaying] = useState(false)
  const [position, setPosition] = useState(0)
  const contextRef = useRef<AudioContext | null>(null)
  const sourcesRef = useRef<AudioBufferSourceNode[]>([])
  const buffersRef = useRef<Map<string, AudioBuffer>>(new Map())
  const rafRef = useRef<number | null>(null)
  const startRef = useRef({ ctxTime: 0, position: 0 })
  const positionRef = useRef(0)
  const projectRef = useRef(project)
  const run = useRef(0)
  useEffect(() => {
    projectRef.current = project
  }, [project])

  const total = useMemo(() => {
    if (!project) return 10
    const end = project.clips.reduce((max, clip) => Math.max(max, clip.start + clip.duration), 0)
    return Math.max(10, end)
  }, [project])

  const setPos = useCallback((value: number) => {
    positionRef.current = value
    setPosition(value)
  }, [])

  const stopSources = useCallback(() => {
    for (const source of sourcesRef.current) {
      try {
        source.stop()
      } catch {
        // already stopped
      }
    }
    sourcesRef.current = []
  }, [])

  const cancelRaf = useCallback(() => {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current)
      rafRef.current = null
    }
  }, [])

  const stop = useCallback(() => {
    run.current++
    stopSources()
    cancelRaf()
    setIsPlaying(false)
  }, [cancelRaf, stopSources])

  const loadBuffer = useCallback(async (filename: string): Promise<AudioBuffer> => {
    const cached = buffersRef.current.get(filename)
    if (cached) return cached
    const context = contextRef.current
    if (!context) throw new Error('AudioContext no disponible')
    const response = await fetch(audioUrl(filename))
    if (!response.ok) throw new Error(`No se pudo cargar ${filename}`)
    const data = await response.arrayBuffer()
    const buffer = await context.decodeAudioData(data)
    const cache = buffersRef.current
    if (cache.size >= 40) cache.delete(cache.keys().next().value!)
    cache.set(filename, buffer)
    return buffer
  }, [])

  const play = useCallback(
    async (from?: number) => {
      const current = projectRef.current
      if (!current) return
      const context = contextRef.current ?? new AudioContext()
      contextRef.current = context
      const session = ++run.current
      await context.resume()
      if (run.current !== session) return
      const startPos = Math.max(0, Math.min(from ?? positionRef.current, total))
      stopSources()
      cancelRaf()

      const tracks = new Map(current.tracks.map((track) => [track.id, track]))
      const clips = current.clips
        .filter(
          (c) =>
            c.audio &&
            !tracks.get(c.trackId)?.muted &&
            c.start + c.duration > startPos &&
            c.status !== 'error',
        )
        .sort((a, b) => a.start - b.start)
      let cursor = 0
      const upcoming = (until: number) => {
        const start = cursor
        while (cursor < clips.length && clips[cursor].start <= until) cursor++
        return Promise.all(
          clips.slice(start, cursor).map(async (clip) => {
            try {
              return { clip, buffer: await loadBuffer(clip.audio!) }
            } catch {
              toast.error('Audio no disponible: ' + clip.audio)
              return null
            }
          }),
        )
      }
      const first = await upcoming(startPos + 15)
      if (run.current !== session) return
      const t0 = context.currentTime + 0.06
      function schedule(batch: typeof first) {
        if (run.current !== session) return
        for (const item of batch) {
          if (!item) continue
          const { clip, buffer } = item
          const track = tracks.get(clip.trackId)
          if (track?.muted) continue
          const clipEnd = clip.start + clip.duration
          if (clipEnd <= startPos) continue
          const when = t0 + Math.max(0, clip.start - startPos)
          const offset = Math.max(0, clip.trimStart + Math.max(0, startPos - clip.start))
          const playDuration = Math.min(clipEnd - Math.max(startPos, clip.start), buffer.duration - offset)
          if (playDuration <= 0.01) continue
          const source = context.createBufferSource()
          source.buffer = buffer
          const gain = context.createGain()
          const volume = Math.max(0, clip.volume) * Math.max(0, track?.volume ?? 1)
          gain.gain.setValueAtTime(volume, when)
          if (clip.fadeIn > 0 && startPos <= clip.start) {
            gain.gain.setValueAtTime(0, when)
            gain.gain.linearRampToValueAtTime(volume, when + Math.min(clip.fadeIn, playDuration))
          }
          if (clip.fadeOut > 0) {
            const fadeStart = when + Math.max(0, playDuration - clip.fadeOut)
            if (fadeStart > when) {
              gain.gain.setValueAtTime(volume, fadeStart)
              gain.gain.linearRampToValueAtTime(0, when + playDuration)
            }
          }
          source.connect(gain)
          gain.connect(context.destination)
          source.start(when, offset, playDuration)
          source.onended = () => {
            sourcesRef.current = sourcesRef.current.filter((x) => x !== source)
          }
          sourcesRef.current.push(source)
        }
      }
      schedule(first)

      startRef.current = { ctxTime: t0, position: startPos }
      setPos(startPos)
      setIsPlaying(true)

      const tick = () => {
        const ctx = contextRef.current
        if (!ctx) return
        const value = startRef.current.position + (ctx.currentTime - startRef.current.ctxTime)
        if (value >= total) {
          setPos(total)
          stop()
          return
        }
        if (clips[cursor]?.start <= value + 10) void upcoming(value + 20).then(schedule)
        setPos(Math.max(0, value))
        rafRef.current = requestAnimationFrame(tick)
      }
      rafRef.current = requestAnimationFrame(tick)
    },
    [cancelRaf, loadBuffer, setPos, stop, stopSources, total],
  )

  const pause = useCallback(() => {
    if (!isPlaying) return
    const context = contextRef.current
    const value = context
      ? startRef.current.position + (context.currentTime - startRef.current.ctxTime)
      : positionRef.current
    stop()
    setPos(Math.min(total, Math.max(0, value)))
  }, [isPlaying, setPos, stop, total])

  const toggle = useCallback(() => {
    if (isPlaying) {
      pause()
    } else {
      void play(positionRef.current >= total ? 0 : positionRef.current)
    }
  }, [isPlaying, pause, play, total])

  const seek = useCallback(
    (value: number) => {
      const clamped = Math.max(0, Math.min(total, value))
      if (isPlaying) {
        void play(clamped)
      } else {
        setPos(clamped)
      }
    },
    [isPlaying, play, setPos, total],
  )

  useEffect(() => {
    stop()
    setPos(0)
    buffersRef.current.clear()
  }, [project?.id, setPos, stop])

  useEffect(
    () => () => {
      stop()
      void contextRef.current?.close()
    },
    [stop],
  )

  return { isPlaying, position, total, play, pause, toggle, seek, stop }
}
