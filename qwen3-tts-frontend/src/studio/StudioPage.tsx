import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AudioLines, Loader2, Plus, X } from 'lucide-react'
import { toast } from 'sonner'
import { studioApi, audioUrl, subtitlesUrl, type Issue, type WorkState } from './api'
import { useBook } from './useBook'
import { ScriptView, CastView } from './components/Workspace'
import './workspace.css'
import { fileToWav } from './audio'
import './studio.css'
import { useStudioPlayer } from './useStudioPlayer'
import { Inspector } from './components/Inspector'
import { LeftPanel } from './components/LeftPanel'
import { PackageModal } from './components/PackageModal'
import { PreflightModal } from './components/PreflightModal'
import { PronunciationModal } from './components/PronunciationModal'
import { QAModal } from './components/QAModal'
import { ReaderModal } from './components/ReaderModal'
import { RerenderModal } from './components/RerenderModal'
import { Timeline } from './components/Timeline'
import { TopBar } from './components/TopBar'
import { DEFAULT_COMPLIANCE, DEFAULT_DUCKING } from './types'
import type {
  ClipTake,
  ComplianceSettings,
  DuckingSettings,
  PackageReport,
  PreflightReport,
  PronunciationDictionary,
  QAReport,
  QARetry,
  RenderResult,
  RerenderPlan,
  RerenderResult,
  StudioChapter,
  StudioCharacter,
  StudioClip,
  StudioHealth,
  StudioHistory,
  StudioMeta,
  StudioProject,
  StudioProjectSummary,
  StudioTrack,
  StudioVoice,
  TakesResponse,
} from './types'

const DEFAULT_VOICES: Record<string, string> = {
  es: 'Ximena_es_F_1',
  en: 'Savannah_en-American_F_1',
  ja: 'Meilin_zh-energetic_F_1',
  zh: 'Meilin_zh-energetic_F_1',
  fr: 'Gaspard_fr_M_1',
  de: 'Liesel_de_F_1',
  pt: 'Leonor_pt_F_1',
  ko: 'Seoyeon_ko_F_1',
  it: 'Ginevra_it_F_1',
  hi: 'Ananya_hi_F_1',
  te: 'Sravya_te_F_1',
}

const COLORS = ['#38bdf8', '#f472b6', '#a78bfa', '#34d399', '#f59e0b', '#fb7185', '#22d3ee', '#c084fc']

export default function StudioPage() {
  const [projects, setProjects] = useState<StudioProjectSummary[]>([])
  const { project, setProject, edit, saving, failure, flush } = useBook()
  const [voices, setVoices] = useState<StudioVoice[]>([])
  const [health, setHealth] = useState<StudioHealth | null>(null)
  const [selectedClipId, setSelectedClipId] = useState<string | null>(null)
  const [selectedCharacterId, setSelectedCharacterId] = useState<string | null>(null)
  const [selectedChapterId, setSelectedChapterId] = useState<string | null>(null)
  const [takesInfo, setTakesInfo] = useState<TakesResponse | null>(null)
  const [takesVersion, setTakesVersion] = useState(0)
  const [pps, setPps] = useState(64)
  const [view, switchView] = useState(localStorage.getItem('aibook.view') || 'Guion')
  const [tools, toggleTools] = useState(false)
  const [work, setWork] = useState<WorkState | null>(null)
  const [issues, setIssues] = useState<Issue[] | null>(null)
  const [checking, setChecking] = useState(false)
  const [connection, setConnection] = useState(false)
  const [startingQueue, setStartingQueue] = useState(false)
  const busy = work?.status === 'running' || work?.status === 'pausing'
  const generatingIds = new Set(work?.remaining ?? [])
  const queueVersion = useRef(0)
  const bookId = project?.id

  const [startingZonos, setStartingZonos] = useState(false)
  const [rendering, setRendering] = useState(false)
  const [renderResult, setRenderResult] = useState<RenderResult | null>(null)
  const [importOpen, setImportOpen] = useState(false)
  const [importText, setImportText] = useState('')
  const [bookFile, setBookFile] = useState<File | null>(null)
  const [importing, setImporting] = useState(false)
  const [loading, setLoading] = useState(true)
  const [draggingClipId, setDraggingClipId] = useState<string | null>(null)
  const [dropTargetId, setDropTargetId] = useState<string | null>(null)
  const [historyInfo, setHistoryInfo] = useState<StudioHistory | null>(null)
  const [meta, setMeta] = useState<StudioMeta | null>(null)
  const [loudness, setLoudness] = useState('none')
  const [preflightOpen, setPreflightOpen] = useState(false)
  const [preflightLoading, setPreflightLoading] = useState(false)
  const [preflightReport, setPreflightReport] = useState<PreflightReport | null>(null)
  const [pronunciationOpen, setPronunciationOpen] = useState(false)
  const [qaOpen, setQaOpen] = useState(false)
  const [qaLoading, setQaLoading] = useState(false)
  const [qaReport, setQaReport] = useState<QAReport | null>(null)
  const [qaRetries, setQaRetries] = useState<QARetry[]>([])
  const [rerenderOpen, setRerenderOpen] = useState(false)
  const [rerenderLoading, setRerenderLoading] = useState(false)
  const [rerenderPlan, setRerenderPlan] = useState<RerenderPlan | null>(null)
  const [rerenderResult, setRerenderResult] = useState<RerenderResult | null>(null)
  const [rerenderPending, setRerenderPending] = useState(false)
  const [packageOpen, setPackageOpen] = useState(false)
  const [packageLoading, setPackageLoading] = useState(false)
  const [packageReport, setPackageReport] = useState<PackageReport | null>(null)
  const [readerOpen, setReaderOpen] = useState(false)
  const processing = busy || startingQueue || rendering || packageLoading || qaLoading || rerenderLoading
  const player = useStudioPlayer(project)

  const selectedClip = useMemo(
    () => project?.clips.find((clip) => clip.id === selectedClipId) ?? null,
    [project, selectedClipId],
  )
  const selectedCharacter = useMemo(
    () => project?.characters.find((character) => character.id === selectedCharacterId) ?? null,
    [project, selectedCharacterId],
  )
  const selectedChapter = useMemo(
    () => (project?.chapters ?? []).find((chapter) => chapter.id === selectedChapterId) ?? null,
    [project, selectedChapterId],
  )

  const startZonos = useCallback(async () => {
    setStartingZonos(true)
    try {
      const result = await studioApi.startZonos()
      toast.success(result.message)
      if (result.available) {
        setHealth(await studioApi.health())
        setVoices(await studioApi.voices())
        return
      }
      for (let attempt = 0; attempt < 10; attempt += 1) {
        await new Promise((resolve) => setTimeout(resolve, 2000))
        const refreshed = await studioApi.health()
        setHealth(refreshed)
        if (refreshed.zonos.available) {
          setVoices(await studioApi.voices())
          toast.success('ZONOS3 conectado')
          return
        }
      }
      toast.info('ZONOS3 sigue cargando el modelo. El indicador cambiará al recargar la página.')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo encender ZONOS3')
    } finally {
      setStartingZonos(false)
    }
  }, [])

  const refreshProjects = useCallback(async () => {
    try {
      setProjects(await studioApi.projects())
    } catch {
      // keep the current list
    }
  }, [])

  const refreshHistory = useCallback(async (projectId: string) => {
    try {
      setHistoryInfo(await studioApi.history(projectId))
    } catch {
      // history status is auxiliary
    }
  }, [])

  useEffect(() => {
    if (!project?.id) {
      setHistoryInfo(null)
      return
    }
    if (!saving) void refreshHistory(project.id)
  }, [project?.id, saving, refreshHistory])

  useEffect(() => {
    if (!project?.id || !selectedClipId) {
      setTakesInfo(null)
      return
    }
    let cancelled = false
    studioApi
      .takes(project.id, selectedClipId)
      .then((data) => {
        if (!cancelled) setTakesInfo(data)
      })
      .catch(() => {
        // takes are auxiliary
      })
    return () => {
      cancelled = true
    }
  }, [project?.id, selectedClipId, takesVersion])

  useEffect(() => {
    let cancelled = false
    const load = async () => {
      try {
        void studioApi
          .health()
          .then((h) => {
            if (!cancelled) setHealth(h)
          })
          .catch(() => {
            if (!cancelled) setHealth(null)
          })
        void studioApi
          .voices()
          .then((v) => {
            if (!cancelled) setVoices(v)
          })
          .catch(() => {
            if (!cancelled) toast.warning('Banco de voces no disponible')
          })
        const [list, metaData] = await Promise.all([studioApi.projects(), studioApi.meta()])
        if (cancelled) return
        setProjects(list)
        setMeta(metaData)
        let first: StudioProject
        if (list.length > 0) {
          first = await studioApi.project(
            list.find((item) => item.id === localStorage.getItem('aibook.lastBook'))?.id ?? list[0].id,
          )
        } else {
          try {
            first = await studioApi.demo()
          } catch {
            first = await studioApi.createProject('Mi primer audiolibro')
          }
        }
        if (cancelled) return

        setProject(first)
        setSelectedClipId(
          first.clips.find((c) => c.id === localStorage.getItem('aibook.last.' + first.id))?.id ??
            first.clips[0]?.id ??
            null,
        )
        setSelectedCharacterId(first.characters[0]?.id ?? null)
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo cargar AIbook Studio')
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    void load()
    return () => {
      cancelled = true
    }
  }, [setProject])

  const updateClip = useCallback(
    (clipId: string, fields: Partial<StudioClip>) => {
      edit((prev) => {
        if (!prev) return prev
        return {
          ...prev,
          clips: prev.clips.map((clip) => {
            if (clip.id !== clipId) return clip
            if (clip.locked && !('locked' in fields) && !('approved' in fields)) return clip
            const next: StudioClip = { ...clip, ...fields }
            if (fields.characterId) {
              const character = prev.characters.find((item) => item.id === fields.characterId)
              if (character) {
                if (fields.voice === undefined) next.voice = character.voice
                if (fields.language === undefined) next.language = character.language
                if (fields.attitude === undefined) next.attitude = character.attitude
                if (fields.speed === undefined) next.speed = character.speed
              }
            }
            if ('trimStart' in fields || 'trimEnd' in fields || 'sourceDuration' in fields) {
              next.duration = Math.max(0.05, next.sourceDuration - next.trimStart - next.trimEnd)
            }
            const audioChanged = (
              ['text', 'voice', 'language', 'speed', 'seed', 'attitude', 'characterId'] as const
            ).some((key) => next[key] !== clip[key])
            if (audioChanged) next.approved = false
            if (audioChanged && next.audio && next.status === 'ready') next.status = 'stale'
            return next
          }),
        }
      })
    },
    [edit],
  )

  const updateCharacter = useCallback(
    (characterId: string, fields: Partial<StudioCharacter>) => {
      edit((prev) =>
        prev
          ? {
              ...prev,
              clips:
                'referenceAudio' in fields
                  ? prev.clips.map((c) =>
                      c.characterId === characterId && c.audio && !c.locked
                        ? { ...c, status: 'stale' as const, approved: false }
                        : c,
                    )
                  : prev.clips,
              characters: prev.characters.map((character) =>
                character.id === characterId ? { ...character, ...fields } : character,
              ),
            }
          : prev,
      )
    },
    [edit],
  )

  const updateTrack = useCallback(
    (trackId: string, fields: Partial<StudioTrack>) => {
      edit((prev) =>
        prev
          ? {
              ...prev,
              tracks: prev.tracks.map((track) => (track.id === trackId ? { ...track, ...fields } : track)),
            }
          : prev,
      )
    },
    [edit],
  )

  const updateDucking = useCallback(
    (fields: Partial<DuckingSettings>) => {
      edit((prev) =>
        prev
          ? {
              ...prev,
              ducking: { ...DEFAULT_DUCKING, ...(prev.ducking ?? {}), ...fields },
            }
          : prev,
      )
    },
    [edit],
  )

  const updateCompliance = useCallback(
    (fields: Partial<ComplianceSettings>) => {
      edit((prev) =>
        prev
          ? {
              ...prev,
              compliance: { ...DEFAULT_COMPLIANCE, ...(prev.compliance ?? {}), ...fields },
            }
          : prev,
      )
    },
    [edit],
  )

  const updatePronunciation = useCallback(
    (pronunciation: PronunciationDictionary) => {
      edit((prev) => (prev ? { ...prev, pronunciation } : prev))
    },
    [edit],
  )

  const addChapter = useCallback(
    (at?: number) => {
      if (!project) return
      const start = Math.max(0, Math.round((at ?? player.position) * 10) / 10)
      const chapters = project.chapters ?? []
      const existing = chapters.find((chapter) => Math.abs(chapter.start - start) < 0.05)
      if (existing) {
        setSelectedChapterId(existing.id)
        setSelectedClipId(null)
        setSelectedCharacterId(null)
        toast.info('Ya hay un capítulo en ese punto')
        return
      }
      const chapter: StudioChapter = {
        id: `chap_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 5)}`,
        title: `Capítulo ${chapters.length + 1}`,
        start,
      }
      edit((prev) =>
        prev
          ? {
              ...prev,
              chapters: [...(prev.chapters ?? []), chapter].sort((a, b) => a.start - b.start),
            }
          : prev,
      )
      setSelectedChapterId(chapter.id)
      setSelectedClipId(null)
      setSelectedCharacterId(null)
      toast.success(`Capítulo marcado en ${start.toFixed(1)} s`)
    },
    [edit, player.position, project],
  )

  const updateChapter = useCallback(
    (chapterId: string, fields: Partial<StudioChapter>) => {
      edit((prev) => {
        if (!prev) return prev
        const chapters = (prev.chapters ?? [])
          .map((chapter) => (chapter.id === chapterId ? { ...chapter, ...fields } : chapter))
          .sort((a, b) => a.start - b.start)
        return { ...prev, chapters }
      })
    },
    [edit],
  )

  const deleteChapter = useCallback(
    (chapterId: string) => {
      edit((prev) =>
        prev
          ? {
              ...prev,
              chapters: (prev.chapters ?? []).filter((chapter) => chapter.id !== chapterId),
            }
          : prev,
      )
      if (selectedChapterId === chapterId) setSelectedChapterId(null)
      toast.success('Capítulo eliminado')
    },
    [edit, selectedChapterId],
  )

  const createLine = useCallback(
    async (character: StudioCharacter, trackId = 'track_voice', start?: number) => {
      if (!(await flush())) return
      if (!project) return
      try {
        const clip = await studioApi.addClip(project.id, {
          text: 'Nueva línea',
          characterId: character.id,
          trackId,
          start: start ?? player.position,
          attitude: character.attitude,
          speed: character.speed,
          volume: trackId === 'track_voice' ? 1 : 0.5,
          type: trackId === 'track_voice' ? 'dialogue' : 'ambience',
        })
        setProject((prev) => (prev ? { ...prev, clips: [...prev.clips, clip] } : prev))
        setSelectedClipId(clip.id)
        setSelectedCharacterId(character.id)
        setSelectedChapterId(null)
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo añadir la línea')
      }
    },
    [flush, player.position, project, setProject],
  )

  const addLine = useCallback(
    async (trackId = 'track_voice', start?: number) => {
      if (!(await flush())) return
      if (!project) return
      let character =
        project.characters.find((item) => item.id === selectedCharacterId) ?? project.characters[0]
      if (!character) {
        try {
          character = (await studioApi.addCharacter(project.id, {
            name: 'Narrador',
            voice: DEFAULT_VOICES[project.language] ?? DEFAULT_VOICES.es,
            language: project.language,
            attitude: 'narracion',
            speed: 1,
            color: COLORS[0],
          })) as StudioCharacter
          setProject((prev) =>
            prev ? { ...prev, characters: [...prev.characters, character as StudioCharacter] } : prev,
          )
        } catch (error) {
          toast.error(error instanceof Error ? error.message : 'No se pudo crear el personaje')
          return
        }
      }
      if (!character) return
      await createLine(character, trackId, start)
    },
    [createLine, flush, project, selectedCharacterId, setProject],
  )

  const addLineForCharacter = useCallback(
    async (characterId: string) => {
      if (!(await flush())) return
      if (!project) return
      const character = project.characters.find((item) => item.id === characterId)
      if (character) await createLine(character)
    },
    [createLine, flush, project],
  )

  const addCharacter = useCallback(async () => {
    if (!(await flush())) return
    if (!project) return
    try {
      const created = (await studioApi.addCharacter(project.id, {
        name: `Personaje ${project.characters.length + 1}`,
        voice: DEFAULT_VOICES[project.language] ?? DEFAULT_VOICES.es,
        language: project.language,
        attitude: 'neutral',
        speed: 1,
        color: COLORS[project.characters.length % COLORS.length],
      })) as StudioCharacter
      setProject((prev) => (prev ? { ...prev, characters: [...prev.characters, created] } : prev))
      setSelectedCharacterId(created.id)
      setSelectedClipId(null)
      setSelectedChapterId(null)
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo crear el personaje')
    }
  }, [flush, project, setProject])

  const assignVoice = useCallback(
    (voice: string) => {
      if (selectedClipId) {
        updateClip(selectedClipId, { voice })
        toast.success(`Voz aplicada al clip: ${voice}`)
        return
      }
      if (selectedCharacterId) {
        updateCharacter(selectedCharacterId, { voice })
        toast.success(`Voz aplicada al personaje: ${voice}`)
        return
      }
      toast.info('Selecciona un personaje o una línea primero')
    },
    [selectedCharacterId, selectedClipId, updateCharacter, updateClip],
  )

  const refresh = useCallback(async () => {
    if (!bookId) return
    const next = await studioApi.project(bookId)
    setRenderResult(null)
    setProject((prev) => (prev?.id === bookId ? next : prev))
    setTakesVersion((n) => n + 1)
    await refreshHistory(bookId)
  }, [bookId, refreshHistory, setProject])

  useEffect(() => {
    if (!bookId) return
    let stopped = false
    let timer: number
    const poll = async () => {
      const version = queueVersion.current
      try {
        const result = await studioApi.queue(bookId)
        if (stopped || version !== queueVersion.current) return
        if (busy && result.status !== 'running' && result.status !== 'pausing') await refresh()
        if (stopped || version !== queueVersion.current) return
        setConnection(false)
        setWork(result)
        if (result.status === 'running' || result.status === 'pausing') timer = window.setTimeout(poll, 1200)
      } catch {
        if (!stopped) {
          setConnection(true)
          timer = window.setTimeout(poll, 4000)
        }
      }
    }
    void poll()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [bookId, busy, refresh])

  const control = async (action: string, ids?: string[]) => {
    if (!bookId || startingQueue || !(await flush())) return
    setStartingQueue(true)
    try {
      if (['start', 'resume', 'retry'].includes(action)) {
        const state = await studioApi.health()
        setHealth(state)
        if (!state.zonos.available) {
          toast.error('Enciende ZONOS3 para generar audio')
          return
        }
        if (!(await flush())) return
      }
      const result = await studioApi.queue(bookId, action, ids)
      if (action !== 'pause') queueVersion.current++
      setWork(result)
      if (result.status === 'finished') await refresh()
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Error en la cola')
    } finally {
      setStartingQueue(false)
    }
  }
  const generateClip = (id: string) => control('start', [id])
  const generatePending = async () => {
    const ids = project?.clips
      .filter((c) => c.text.trim() && !c.locked && c.status !== 'ready')
      .map((c) => c.id)
    if (!ids?.length) {
      toast.info('No hay líneas pendientes desbloqueadas')
      return
    }
    await control('start', ids)
  }

  const navigate = async (name: string) => {
    if (processing || !(await flush())) return
    toggleTools(false)
    switchView(name)
    if (name === 'Guion' || name === 'Mezcla') localStorage.setItem('aibook.view', name)
    if (name === 'Biblioteca') await refreshProjects()
    if (name === 'Exportar' && bookId) {
      setIssues(null)
      setChecking(true)
      try {
        setIssues(await studioApi.issues(bookId))
      } catch {
        toast.error('No se pudo verificar el proyecto')
      } finally {
        setChecking(false)
      }
    }
  }

  const render = useCallback(
    async (draft = false) => {
      if (!(await flush())) return
      if (!project) return
      setRenderResult(null)
      setRendering(true)
      try {
        const result = await studioApi.render(project.id, loudness, project.ducking, draft)
        setRenderResult(result)
        const loudnessText = typeof result.lufs === 'number' ? ` · ${result.lufs.toFixed(1)} LUFS` : ''
        const duckText = result.ducking?.enabled ? ` · ducking ${result.ducking.amountDb} dB` : ''
        toast.success(`Mezcla lista: ${result.duration.toFixed(1)} s${loudnessText}${duckText}`)
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo renderizar')
      } finally {
        setRendering(false)
      }
    },
    [flush, loudness, project],
  )

  const runPreflight = useCallback(async () => {
    if (!(await flush())) return
    if (!project) return
    setPreflightOpen(true)
    setPreflightLoading(true)
    try {
      const report = await studioApi.preflight(project.id, loudness, project.ducking)
      setPreflightReport(report)
    } catch (error) {
      setPreflightReport(null)
      toast.error(error instanceof Error ? error.message : 'No se pudo ejecutar el preflight')
    } finally {
      setPreflightLoading(false)
    }
  }, [flush, loudness, project])

  const runRerender = useCallback(
    async (preview: boolean, includePending = rerenderPending) => {
      if (!(await flush())) return
      if (!project) return
      setRerenderOpen(true)
      setRerenderLoading(true)
      if (preview) setRerenderResult(null)
      try {
        const result = await studioApi.rerender(project.id, { preview, includePending })
        setRerenderPlan(result.plan)
        if (!preview) {
          setRerenderResult(result)
          if (result.project) {
            setProject(result.project)
          }
          setTakesVersion((value) => value + 1)
          const errors = result.errors?.length ?? 0
          const announce = errors ? toast.warning : toast.success
          announce(`Regeneradas ${result.generated ?? 0} líneas${errors ? ` · ${errors} errores` : ''}`)
        }
      } catch (error) {
        if (preview) setRerenderPlan(null)
        toast.error(error instanceof Error ? error.message : 'No se pudo regenerar')
      } finally {
        setRerenderLoading(false)
      }
    },
    [flush, project, rerenderPending, setProject],
  )

  const runQa = useCallback(
    async (retry = false) => {
      if (!(await flush())) return
      if (!project) return
      setQaOpen(true)
      setQaLoading(true)
      if (!retry) setQaRetries([])
      try {
        const result = await studioApi.qa(project.id, { retry, maxRetries: 1 })
        setQaReport(result.report)
        setQaRetries((prev) => (retry ? [...result.retries, ...prev] : result.retries))
        if (retry && result.retries.length > 0) {
          const improved = result.retries.filter((item) => item.improved).length
          toast.success(`Reintentos: ${improved} de ${result.retries.length} tomas mejoradas`)
          const refreshed = await studioApi.project(project.id)

          setProject(refreshed)
        } else if (!retry) {
          const announce = result.report.passed ? toast.success : toast.warning
          announce(
            result.report.passed
              ? 'QA: todos los clips están bien'
              : `QA: ${result.report.issueCount} clips con problemas`,
          )
        }
      } catch (error) {
        if (!retry) setQaReport(null)
        toast.error(error instanceof Error ? error.message : 'No se pudo ejecutar el QA')
      } finally {
        setQaLoading(false)
      }
    },
    [flush, project, setProject],
  )

  const runPackage = useCallback(async () => {
    if (!(await flush())) return
    if (!project) return
    setPackageOpen(true)
    setPackageLoading(true)
    try {
      const report = await studioApi.package(project.id, loudness, project.chapters, project.ducking)
      setPackageReport(report)
    } catch (error) {
      setPackageReport(null)
      toast.error(error instanceof Error ? error.message : 'No se pudo generar el paquete')
    } finally {
      setPackageLoading(false)
    }
  }, [flush, loudness, project])

  const upload = useCallback(
    async (trackId: string, file: File, start: number) => {
      if (!(await flush())) return
      if (!project) return
      try {
        const wav = await fileToWav(file)
        const clip = await studioApi.uploadAudio(project.id, trackId, wav, start, file.name)
        setProject((prev) => (prev ? { ...prev, clips: [...prev.clips, clip] } : prev))
        setSelectedClipId(clip.id)
        toast.success('Audio añadido a la pista')
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo subir el audio')
      }
    },
    [flush, project, setProject],
  )

  const replaceAudio = useCallback(
    async (clipId: string, file: File) => {
      if (!(await flush())) return
      if (!project) return
      const clip = project.clips.find((item) => item.id === clipId)
      if (!clip) return
      try {
        const wav = await fileToWav(file)
        const created = await studioApi.uploadAudio(project.id, clip.trackId, wav, clip.start, file.name)
        await studioApi.deleteClip(project.id, clipId)
        setProject((prev) =>
          prev
            ? {
                ...prev,
                clips: prev.clips.map((item) => (item.id === clipId ? created : item)),
              }
            : prev,
        )
        setSelectedClipId(created.id)
        toast.success('Audio reemplazado')
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo reemplazar el audio')
      }
    },
    [flush, project, setProject],
  )

  const duplicateClip = useCallback(
    async (clip: StudioClip) => {
      if (!(await flush())) return
      if (!project) return
      try {
        const created = await studioApi.addClip(project.id, {
          text: clip.text,
          characterId: clip.characterId,
          trackId: clip.trackId,
          start: clip.start + clip.duration + 0.1,
          voice: clip.voice,
          language: clip.language,
          attitude: clip.attitude,
          speed: clip.speed,
          volume: clip.volume,
          type: clip.type,
        })
        setProject((prev) => (prev ? { ...prev, clips: [...prev.clips, created] } : prev))
        setSelectedClipId(created.id)
        toast.success('Línea duplicada. Genera su audio.')
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo duplicar')
      }
    },
    [flush, project, setProject],
  )

  const splitClipAt = useCallback(
    async (clipId: string, at: number) => {
      if (!(await flush())) return
      if (!project) return
      try {
        const result = await studioApi.splitClip(project.id, clipId, at)
        setProject((prev) =>
          prev
            ? {
                ...prev,
                clips: prev.clips
                  .map((item) => (item.id === clipId ? result.left : item))
                  .concat(result.right),
              }
            : prev,
        )
        setSelectedClipId(result.right.id)
        toast.success('Clip dividido')
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo dividir el clip')
      }
    },
    [flush, project, setProject],
  )

  const deleteClip = useCallback(
    async (clipId: string) => {
      if (!(await flush())) return
      if (!project) return
      try {
        await studioApi.deleteClip(project.id, clipId)
        setProject((prev) =>
          prev ? { ...prev, clips: prev.clips.filter((item) => item.id !== clipId) } : prev,
        )
        if (selectedClipId === clipId) setSelectedClipId(null)
        toast.success('Clip eliminado')
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo eliminar')
      }
    },
    [flush, project, selectedClipId, setProject],
  )

  const deleteCharacter = useCallback(
    async (characterId: string) => {
      if (!(await flush())) return
      if (!project) return
      try {
        await studioApi.deleteCharacter(project.id, characterId)
        setProject((prev) =>
          prev
            ? {
                ...prev,
                characters: prev.characters.filter((item) => item.id !== characterId),
                clips: prev.clips.map((clip) =>
                  clip.characterId === characterId ? { ...clip, characterId: null } : clip,
                ),
              }
            : prev,
        )
        if (selectedCharacterId === characterId) setSelectedCharacterId(null)
        toast.success('Personaje eliminado')
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo eliminar')
      }
    },
    [flush, project, selectedCharacterId, setProject],
  )

  const selectProject = useCallback(
    async (id: string) => {
      if (!(await flush())) return
      if (!id || id === project?.id) return
      try {
        const next = await studioApi.project(id)

        setProject(next)
        switchView('Guion')
        setSelectedClipId(
          next.clips.find((c) => c.id === localStorage.getItem('aibook.last.' + next.id))?.id ??
            next.clips[0]?.id ??
            null,
        )
        setSelectedCharacterId(next.characters[0]?.id ?? null)
        setSelectedChapterId(null)
        setRenderResult(null)
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo abrir el proyecto')
      }
    },
    [flush, project?.id, setProject],
  )

  const newProject = useCallback(async () => {
    if (!(await flush())) return
    const title = window.prompt('Nombre del proyecto', 'Nuevo audiolibro')
    if (!title) return
    try {
      const created = await studioApi.createProject(title, project?.language ?? 'es')

      setProject(created)
      switchView('Guion')
      setSelectedClipId(null)
      setSelectedCharacterId(null)
      setSelectedChapterId(null)
      setRenderResult(null)
      await refreshProjects()
      toast.success('Proyecto creado')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo crear el proyecto')
    }
  }, [flush, project?.language, refreshProjects, setProject])

  const loadDemo = useCallback(async () => {
    if (!(await flush())) return
    try {
      const demo = await studioApi.demo()

      setProject(demo)
      switchView('Guion')
      setSelectedClipId(demo.clips[0]?.id ?? null)
      setSelectedCharacterId(demo.characters[0]?.id ?? null)
      setSelectedChapterId(null)
      setRenderResult(null)
      await refreshProjects()
      toast.success('Demo cargada')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo cargar la demo')
    }
  }, [flush, refreshProjects, setProject])

  const restoreHistory = useCallback(
    async (direction: 'undo' | 'redo') => {
      if (!(await flush())) return
      if (!project) return
      try {
        const restored =
          direction === 'undo' ? await studioApi.undo(project.id) : await studioApi.redo(project.id)

        setProject(restored)
        setSelectedClipId((current) =>
          current && restored.clips.some((clip) => clip.id === current)
            ? current
            : (restored.clips[0]?.id ?? null),
        )
        setSelectedCharacterId((current) =>
          current && restored.characters.some((character) => character.id === current)
            ? current
            : (restored.characters[0]?.id ?? null),
        )
        void refreshHistory(restored.id)
        toast.success(direction === 'undo' ? 'Cambio deshecho' : 'Cambio rehecho')
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo cambiar el historial')
      }
    },
    [flush, project, refreshHistory, setProject],
  )

  const transferClipTo = useCallback(
    async (clipId: string, targetProjectId: string, mode: 'move' | 'copy') => {
      if (!(await flush())) return
      if (!project || targetProjectId === project.id) return
      try {
        await studioApi.transferClip(project.id, clipId, targetProjectId, mode)
        if (mode === 'move') {
          setProject((prev) =>
            prev ? { ...prev, clips: prev.clips.filter((item) => item.id !== clipId) } : prev,
          )
          if (selectedClipId === clipId) setSelectedClipId(null)
        }
        await refreshProjects()
        const target = projects.find((item) => item.id === targetProjectId)
        toast.success(
          mode === 'copy'
            ? `Clip copiado a ${target?.title ?? 'otro proyecto'}`
            : `Clip movido a ${target?.title ?? 'otro proyecto'}`,
        )
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo mover el clip')
      }
    },
    [flush, project, projects, refreshProjects, selectedClipId, setProject],
  )

  const importScript = useCallback(async () => {
    if (!(await flush())) return
    setImporting(true)
    try {
      const parsed = importText.trim().startsWith('{')
        ? JSON.parse(importText)
        : {
            titulo: importText.trim().slice(0, 48).split('\n')[0],
            personajes: { voz: { nombre: 'Narración', lang: 'es', voz: 'Ximena_es_F_1' } },
            lineas: importText
              .trim()
              .split(/\n+/)
              .flatMap((p) => p.match(/.{1,380}(?:\s|$)|.{1,380}/gu) ?? [])
              .filter((t) => t.trim())
              .map((texto) => ({ texto, personaje: 'voz', tipo: 'narracion' })),
          }
      const created = await studioApi.importScript(parsed)

      setProject(created)
      switchView('Guion')
      setSelectedClipId(created.clips[0]?.id ?? null)
      setSelectedCharacterId(created.characters[0]?.id ?? null)
      setSelectedChapterId(null)
      setRenderResult(null)
      setImportOpen(false)
      setImportText('')
      await refreshProjects()
      toast.success('Guion importado. Genera las líneas pendientes.')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'JSON inválido o importación fallida')
    } finally {
      setImporting(false)
    }
  }, [flush, importText, refreshProjects, setProject])

  const importBookFile = useCallback(async () => {
    if (!(await flush())) return
    if (!bookFile) return
    setImporting(true)
    try {
      const info = await studioApi.previewBook(bookFile)
      if (
        !window.confirm(
          [
            info.title,
            info.stats.lines + ' líneas · ' + info.chapters.length + ' capítulos',
            info.chapters
              .slice(0, 5)
              .map((c) => c.title)
              .join(' · '),
            'Reparto: ' + info.characters.map((c) => c.name).join(', '),
            '¿Crear proyecto?',
          ].join('\n'),
        )
      )
        return
      const created = await studioApi.importBook(bookFile)

      setProject(created)
      switchView('Guion')
      setSelectedClipId(created.clips[0]?.id ?? null)
      setSelectedCharacterId(created.characters[0]?.id ?? null)
      setSelectedChapterId(null)
      setRenderResult(null)
      setImportOpen(false)
      setBookFile(null)
      await refreshProjects()
      const stats = created.import?.stats
      if (stats) {
        toast.success(
          `Libro importado: ${stats.chapters} capítulos, ${stats.characters} personajes, ${stats.lines} líneas. Revisa el elenco propuesto.`,
        )
      } else {
        toast.success('Libro importado. Revisa el elenco propuesto.')
      }
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo importar el libro')
    } finally {
      setImporting(false)
    }
  }, [bookFile, flush, refreshProjects, setProject])

  const saveTake = useCallback(
    async (clipId: string, label?: string) => {
      if (!(await flush())) return
      if (!project) return
      try {
        const data = await studioApi.saveTake(project.id, clipId, label)
        setTakesInfo(data)
        setTakesVersion((value) => value + 1)
        toast.success('Toma guardada')
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo guardar la toma')
      }
    },
    [flush, project],
  )

  const activateTake = useCallback(
    async (clipId: string, takeId: string) => {
      if (!(await flush())) return
      if (!project) return
      try {
        const result = await studioApi.activateTake(project.id, clipId, takeId)
        setProject((prev) =>
          prev
            ? {
                ...prev,
                clips: prev.clips.map((item) => (item.id === clipId ? result.clip : item)),
              }
            : prev,
        )
        setTakesInfo({
          projectId: result.projectId,
          clipId: result.clipId,
          activeTakeId: result.activeTakeId,
          takes: result.takes,
        })
        setTakesVersion((value) => value + 1)
        toast.success('Toma fijada como audio del clip')
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo fijar la toma')
      }
    },
    [flush, project, setProject],
  )

  const deleteTake = useCallback(
    async (clipId: string, takeId: string) => {
      if (!(await flush())) return
      if (!project) return
      try {
        await studioApi.deleteTake(project.id, clipId, takeId)
        const data = await studioApi.takes(project.id, clipId)
        setTakesInfo(data)
        setTakesVersion((value) => value + 1)
        toast.success('Toma eliminada')
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo eliminar la toma')
      }
    },
    [flush, project],
  )

  const previewClip = useCallback(
    (clip: StudioClip) => {
      player.seek(clip.start)
      void player.play(clip.start)
    },
    [player],
  )

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null
      const tag = target?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || target?.isContentEditable) return
      if (
        readerOpen ||
        importOpen ||
        pronunciationOpen ||
        qaOpen ||
        packageOpen ||
        preflightOpen ||
        rerenderOpen ||
        busy ||
        tag === 'BUTTON'
      )
        return
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'z') {
        event.preventDefault()
        void restoreHistory(event.shiftKey ? 'redo' : 'undo')
        return
      }
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'y') {
        event.preventDefault()
        void restoreHistory('redo')
        return
      }
      if (event.code === 'Space') {
        event.preventDefault()
        player.toggle()
        return
      }
      if (view !== 'Mezcla') return
      if ((event.key === 'Delete' || event.key === 'Backspace') && selectedChapterId) {
        event.preventDefault()
        deleteChapter(selectedChapterId)
        return
      }
      if ((event.key === 'Delete' || event.key === 'Backspace') && selectedClipId) {
        event.preventDefault()
        void deleteClip(selectedClipId)
        return
      }
      if ((event.key === 's' || event.key === 'S') && selectedClipId && project) {
        const clip = project.clips.find((item) => item.id === selectedClipId)
        if (
          clip &&
          player.position > clip.start + 0.05 &&
          player.position < clip.start + clip.duration - 0.05
        ) {
          event.preventDefault()
          void splitClipAt(selectedClipId, player.position)
        }
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [
    view,
    busy,
    importOpen,
    pronunciationOpen,
    qaOpen,
    packageOpen,
    preflightOpen,
    rerenderOpen,
    deleteChapter,
    deleteClip,
    player,
    project,
    readerOpen,
    restoreHistory,
    selectedChapterId,
    selectedClipId,
    splitClipAt,
  ])

  useEffect(() => {
    if (bookId) localStorage.setItem('aibook.lastBook', bookId)
    if (bookId && selectedClipId) localStorage.setItem('aibook.last.' + bookId, selectedClipId)
  }, [bookId, selectedClipId])

  const pick = (c: StudioClip) => {
    setSelectedClipId(c.id)
    setSelectedCharacterId(c.characterId ?? null)
    setSelectedChapterId(null)
    player.seek(c.start)
  }
  const readAlong = async () => {
    if (!(await flush())) return
    player.stop()
    ;(document.getElementById('ab-preview') as HTMLAudioElement)?.pause()
    setReaderOpen(true)
  }
  const shared = project && { book: project, commit: edit, refresh, flush }

  if (loading) {
    return (
      <div className="studio-shell flex h-screen items-center justify-center text-slate-300">
        <Loader2 className="mr-2 h-5 w-5 animate-spin text-sky-400" /> Cargando AIbook Studio…
      </div>
    )
  }

  return (
    <div className="studio-shell flex h-screen flex-col overflow-hidden text-slate-100">
      <header className="ab ab-header">
        <div className="ab-row">
          <strong>◖ııı◗ AIbook <small>0.2.0</small></strong>
          <span className="book-name">{project?.title}</span>
          {startingQueue && <small role="status">Conectando con la cola…</small>}
          {project && (
            <small role="status">{failure ? 'Sin guardar' : saving ? 'Guardando…' : 'Guardado'}</small>
          )}
          <div className="ab-row end">
            {health?.zonos.available ? (
              <small>● ZONOS3</small>
            ) : (
              <button disabled={startingZonos} onClick={startZonos}>
                {startingZonos ? 'Iniciando…' : 'Encender ZONOS3'}
              </button>
            )}
            <button disabled={processing} onClick={() => toggleTools(!tools)}>
              {tools ? 'Cerrar herramientas' : 'Herramientas'}
            </button>
            <button disabled={processing} className="action" onClick={() => void navigate('Exportar')}>
              Exportar ↗
            </button>
          </div>
        </div>
        <nav className="ab-row" inert={processing}>
          {['Biblioteca', 'Guion', 'Personajes', 'Mezcla'].map((v) => (
            <button key={v} className={view === v ? 'chosen' : ''} onClick={() => void navigate(v)}>
              {v}
            </button>
          ))}
          <button
            className="end"
            disabled={!historyInfo?.canUndo}
            onClick={() => void restoreHistory('undo')}
          >
            ↶ Deshacer
          </button>
          <button disabled={!historyInfo?.canRedo} onClick={() => void restoreHistory('redo')}>
            ↷ Rehacer
          </button>
          <button
            onClick={async () => {
              if (await flush()) setPronunciationOpen(true)
            }}
          >
            Pronunciación
          </button>
          <button onClick={readAlong}>Lector</button>
        </nav>
        {failure && project && (
          <div className="ab-row" role="alert">
            {failure}
            <button onClick={() => void flush()}>Reintentar</button>
            <a
              download={project.id + '.json'}
              href={'data:application/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(project))}
            >
              Descargar copia local
            </a>
          </div>
        )}
        {connection && <p role="alert">Sin conexión a la cola. Reintentando…</p>}
        {work?.status && (
          <div className="ab-row ab-job" role="status">
            <progress value={work.total - work.remaining.length} max={work.total} />
            {busy ? 'Generando' : work.status === 'paused' ? 'En pausa' : 'Resultado'} · {work.done} listas ·{' '}
            {work.skipped} omitidas · {Object.keys(work.errors).length} errores · {work.remaining.length}{' '}
            pendientes
            {busy && work.done > 0
              ? ' · ≈ ' + Math.ceil((work.elapsed / work.done) * work.remaining.length) + ' s'
              : ''}
            {busy ? (
              <button disabled={work.status === 'pausing'} onClick={() => void control('pause')}>
                {work.status === 'pausing' ? 'Terminando frase…' : 'Pausar tras esta frase'}
              </button>
            ) : (
              <>
                {work.status === 'paused' && <button onClick={() => void control('resume')}>Reanudar</button>}
                {work.status === 'finished' && !!Object.keys(work.errors).length && (
                  <button onClick={() => void control('retry')}>Reintentar errores</button>
                )}
                <button onClick={() => void control('clear')}>
                  {work.status === 'paused' ? 'Descartar pendientes' : 'Cerrar'}
                </button>
              </>
            )}
            {!!Object.keys(work.errors).length && (
              <details>
                <summary>Ver errores</summary>
                {Object.entries(work.errors).map(([id, e]) => (
                  <p key={id}>
                    {project?.clips.find((c) => c.id === id)?.text} · {e}
                  </p>
                ))}
              </details>
            )}
          </div>
        )}
      </header>
      <div inert={processing} className="flex min-h-0 flex-1 flex-col">
        {tools && (
          <TopBar
            projects={projects}
            project={project}
            health={health}
            saving={saving}
            rendering={rendering}
            generatingCount={generatingIds.size}
            renderResult={renderResult}
            onSelectProject={(id) => void selectProject(id)}
            onNewProject={() => void newProject()}
            onDemo={() => void loadDemo()}
            onImport={() => setImportOpen(true)}
            onGeneratePending={() => void generatePending()}
            onRender={() => void render()}
            canUndo={historyInfo?.canUndo ?? false}
            canRedo={historyInfo?.canRedo ?? false}
            onUndo={() => void restoreHistory('undo')}
            onRedo={() => void restoreHistory('redo')}
            loudnessPresets={meta?.loudnessPresets ?? []}
            loudness={loudness}
            onLoudness={setLoudness}
            onPreflight={() => void runPreflight()}
            onQa={() => void runQa()}
            onPronunciation={async () => {
              if (await flush()) setPronunciationOpen(true)
            }}
            onRerender={() => void runRerender(true)}
            onPackage={() => void runPackage()}
            onReader={readAlong}
            startingZonos={startingZonos}
            onStartZonos={() => void startZonos()}
          />
        )}

        {project && view === 'Mezcla' ? (
          <div className="studio-glass studio-glass-bar z-10 flex h-10 shrink-0 items-center gap-1.5 overflow-x-auto px-3">
            {projects.map((item) => {
              const active = item.id === project.id
              const isDrop = dropTargetId === item.id && draggingClipId !== null && item.id !== project.id
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => void selectProject(item.id)}
                  onDragOver={(event) => {
                    if (!draggingClipId || item.id === project.id) return
                    event.preventDefault()
                    event.dataTransfer.dropEffect = event.altKey ? 'copy' : 'move'
                    setDropTargetId(item.id)
                  }}
                  onDragLeave={() => setDropTargetId((prev) => (prev === item.id ? null : prev))}
                  onDrop={(event) => {
                    event.preventDefault()
                    const clipId = draggingClipId || event.dataTransfer.getData('text/aibook-clip')
                    const mode = event.altKey ? 'copy' : 'move'
                    setDropTargetId(null)
                    setDraggingClipId(null)
                    if (clipId && item.id !== project.id) void transferClipTo(clipId, item.id, mode)
                  }}
                  className={`studio-project-tab flex h-7 shrink-0 items-center gap-1.5 rounded-full border px-2.5 text-[11px] ${
                    active
                      ? 'border-sky-300/60 bg-sky-400/15 text-sky-100'
                      : 'border-white/10 bg-white/[0.03] text-slate-300 hover:border-white/25 hover:bg-white/[0.07]'
                  } ${isDrop ? 'studio-project-tab-drop' : ''}`}
                  title={`${item.title} · ${item.clipCount} clips`}
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${active ? 'bg-sky-300' : 'bg-slate-600'}`} />
                  <span className="max-w-[140px] truncate">{item.title}</span>
                  <span className="text-[9px] text-slate-500">{item.clipCount}</span>
                </button>
              )
            })}
            <span className="ml-auto hidden shrink-0 pl-3 text-[9px] text-slate-500 md:block">
              Arrastra un clip a una pestaña para moverlo · Alt = copiar
            </span>
          </div>
        ) : null}

        {project && shared ? (
          view === 'Mezcla' ? (
            <div className="flex min-h-0 flex-1 overflow-x-auto ab-mix">
              <LeftPanel
                project={project}
                voices={voices}
                selectedClipId={selectedClipId}
                selectedCharacterId={selectedCharacterId}
                onSelectClip={(id) => {
                  setSelectedClipId(id)
                  setSelectedChapterId(null)
                  const clip = project.clips.find((item) => item.id === id)
                  if (clip?.characterId) setSelectedCharacterId(clip.characterId)
                }}
                onSelectCharacter={(id) => {
                  setSelectedCharacterId(id)
                  setSelectedClipId(null)
                  setSelectedChapterId(null)
                }}
                onAddLine={() => void addLine('track_voice', player.position)}
                onAddCharacter={() => void addCharacter()}
                onAssignVoice={assignVoice}
              />
              <main className="flex min-w-0 flex-1 flex-col">
                <Timeline
                  project={project}
                  selectedClipId={selectedClipId}
                  onSelectClip={(id) => {
                    setSelectedClipId(id)
                    if (id) setSelectedChapterId(null)
                  }}
                  onUpdateClip={updateClip}
                  onUpdateTrack={updateTrack}
                  onAddLine={(trackId, start) => void addLine(trackId, start)}
                  onUpload={(trackId, file, start) => void upload(trackId, file, start)}
                  onGenerate={(clipId) => void generateClip(clipId)}
                  generatingIds={generatingIds}
                  position={player.position}
                  total={player.total}
                  isPlaying={player.isPlaying}
                  onTogglePlay={player.toggle}
                  onStop={player.stop}
                  onSeek={player.seek}
                  pps={pps}
                  onPps={setPps}
                  onClipDragStart={(clipId) => setDraggingClipId(clipId)}
                  onClipDragEnd={() => {
                    setDraggingClipId(null)
                    setDropTargetId(null)
                  }}
                  selectedChapterId={selectedChapterId}
                  onSelectChapter={(id) => {
                    setSelectedChapterId(id)
                    if (id) {
                      setSelectedClipId(null)
                      setSelectedCharacterId(null)
                    }
                  }}
                  onAddChapter={(at) => addChapter(at)}
                  onUpdateChapter={updateChapter}
                />
              </main>
              <Inspector
                project={project}
                clip={selectedClip}
                character={selectedCharacter}
                voices={voices}
                generating={selectedClip ? generatingIds.has(selectedClip.id) : false}
                onUpdateClip={updateClip}
                onUpdateCharacter={updateCharacter}
                onDeleteClip={(clipId) => void deleteClip(clipId)}
                onDeleteCharacter={(characterId) => void deleteCharacter(characterId)}
                onGenerateClip={(clipId) => void generateClip(clipId)}
                onPreviewClip={previewClip}
                onAddLineForCharacter={(characterId) => void addLineForCharacter(characterId)}
                onDuplicateClip={(clip) => void duplicateClip(clip)}
                onReplaceAudio={(clipId, file) => void replaceAudio(clipId, file)}
                playhead={player.position}
                onSplitClip={(clipId, at) => void splitClipAt(clipId, at)}
                chapter={selectedChapter}
                onUpdateChapter={updateChapter}
                onDeleteChapter={deleteChapter}
                onSeek={player.seek}
                onUpdateDucking={updateDucking}
                onUpdateCompliance={updateCompliance}
                takes={
                  selectedClip && takesInfo?.clipId === selectedClip.id ? (takesInfo.takes as ClipTake[]) : []
                }
                activeTakeId={
                  selectedClip && takesInfo?.clipId === selectedClip.id ? takesInfo.activeTakeId : null
                }
                onSaveTake={(clipId, label) => void saveTake(clipId, label)}
                onActivateTake={(clipId, takeId) => void activateTake(clipId, takeId)}
                onDeleteTake={(clipId, takeId) => void deleteTake(clipId, takeId)}
              />
            </div>
          ) : view === 'Biblioteca' ? (
            <section className="ab ab-page">
              <h1>Biblioteca</h1>
              <label>
                Nombre del libro abierto
                <input value={project.title} onChange={(e) => edit({ ...project, title: e.target.value })} />
              </label>
              <div className="ab-row">
                <button className="action" onClick={() => setImportOpen(true)}>
                  Importar libro o pegar texto
                </button>
                <button onClick={newProject}>+ Nuevo proyecto</button>
                <button onClick={loadDemo}>Abrir demo</button>
              </div>
              <div className="ab-grid">
                {projects.map((item) => (
                  <div key={item.id} className="ab-card">
                    <small>
                      {item.characterCount} personajes · {Math.round(item.duration / 60)} min
                    </small>
                    <h2>{item.title}</h2>
                    <progress value={item.readyCount} max={item.clipCount || 1} />
                    <p>
                      {item.readyCount} de {item.clipCount} clips con audio
                    </p>
                    <button
                      onClick={() => (item.id === project.id ? navigate('Guion') : selectProject(item.id))}
                    >
                      Continuar →
                    </button>
                  </div>
                ))}
              </div>
            </section>
          ) : view === 'Personajes' ? (
            <CastView
              {...shared}
              voices={voices}
              add={addCharacter}
              change={updateCharacter}
              inspect={(id) => {
                setSelectedCharacterId(id)
                setSelectedChapterId(null)
                setSelectedClipId(null)
                void navigate('Mezcla')
              }}
            />
          ) : view === 'Exportar' ? (
            <section className="ab ab-page">
              <h1>Exportar audiolibro</h1>
              <div className="ab-grid">
                <div className="ab-card">
                  <h2>
                    {checking
                      ? 'Verificando…'
                      : issues === null
                        ? 'Verificación pendiente'
                        : issues.length
                          ? issues.length + ' incidencias'
                          : 'Sin audios pendientes'}
                  </h2>
                  <p>
                    {project.chapters?.length || 0} marcadores ·{' '}
                    {
                      project.clips.filter(
                        (c) => ['dialogue', 'thought', 'narration'].includes(c.type) && c.text && !c.approved,
                      ).length
                    }{' '}
                    líneas sin aprobación manual
                  </p>
                  <div className="ab-row">
                    <button onClick={() => void navigate('Exportar')}>Verificar</button>
                    <button onClick={() => void runQa()}>Calidad de voz</button>
                    <button onClick={runPreflight}>Validación ACX</button>
                  </div>
                  {issues?.map((i) => (
                    <button
                      key={i.id}
                      onClick={() => {
                        const c = project.clips.find((c) => c.id === i.id)
                        if (c) {
                          pick(c)
                          void navigate(
                            ['dialogue', 'thought', 'narration'].includes(c.type) ? 'Guion' : 'Mezcla',
                          )
                        }
                      }}
                    >
                      #{i.index} · {i.reason} · {i.text}
                    </button>
                  ))}
                </div>
                <div className="ab-card">
                  <h2>Audio y capítulos</h2>
                  <label>
                    Sonoridad
                    <select value={loudness} onChange={(e) => setLoudness(e.target.value)}>
                      {meta?.loudnessPresets.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.label}
                        </option>
                      ))}
                    </select>
                  </label>
                  <div className="ab-row">
                    <button
                      className="action"
                      disabled={!!issues?.length || !issues || rendering}
                      onClick={() => void render()}
                    >
                      {rendering ? 'Mezclando…' : 'Crear WAV'}
                    </button>
                    <button disabled={!!issues?.length || !issues || packageLoading} onClick={runPackage}>
                      M4B y MP3 por capítulos
                    </button>
                    <button disabled={rendering} onClick={() => void render(true)}>
                      Borrador WAV parcial
                    </button>
                  </div>
                  {renderResult && (
                    <a href={audioUrl(renderResult.filename)} download>
                      Descargar {renderResult.filename}
                    </a>
                  )}
                  <h3>Subtítulos</h3>
                  <div className="ab-row">
                    <a href={subtitlesUrl(project.id)} download>
                      SRT
                    </a>
                    <a href={subtitlesUrl(project.id, 'vtt')} download>
                      VTT
                    </a>
                  </div>
                  <button
                    onClick={() => {
                      setSelectedCharacterId(null)
                      setSelectedChapterId(null)
                      setSelectedClipId(null)
                      void navigate('Mezcla')
                    }}
                  >
                    Metadatos y mezcla
                  </button>
                </div>
              </div>
            </section>
          ) : (
            <ScriptView
              key={project.id}
              {...shared}
              selected={selectedClipId}
              select={pick}
              update={updateClip}
              generate={(ids) => void control('start', ids)}
              add={() =>
                void addLine(
                  'track_voice',
                  project.clips.reduce((n, c) => Math.max(n, c.start + c.duration), 0) + 0.35,
                )
              }
              takes={takesInfo?.clipId === selectedClipId ? (takesInfo?.takes ?? []) : []}
              activate={activateTake}
              meta={meta}
              position={player.position}
              playing={player.isPlaying}
              inspect={() => void navigate('Mezcla')}
            />
          )
        ) : (
          <div className="flex flex-1 items-center justify-center">
            <div className="studio-glass studio-modal w-full max-w-md rounded-xl p-6 text-center">
              <AudioLines className="mx-auto h-8 w-8 text-sky-400" />
              <h1 className="mt-3 text-lg font-semibold">AIbook Studio</h1>
              <p className="mt-1 text-xs text-slate-400">
                Convierte texto en audio con voces, tiempos y pistas. Carga la demo o crea un proyecto.
              </p>
              <div className="mt-4 flex justify-center gap-2">
                <button
                  type="button"
                  onClick={() => void loadDemo()}
                  className="rounded-md bg-sky-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-sky-400"
                >
                  Cargar demo
                </button>
                <button
                  type="button"
                  onClick={() => void newProject()}
                  className="flex items-center gap-1 rounded-md border border-white/10 px-3 py-1.5 text-xs text-slate-300 hover:bg-white/5"
                >
                  <Plus className="h-3.5 w-3.5" /> Nuevo proyecto
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
      <footer className="ab ab-row ab-player">
        <button
          onClick={() => {
            ;(document.getElementById('ab-preview') as HTMLAudioElement).pause()
            player.toggle()
          }}
        >
          {player.isPlaying ? 'Ⅱ Pausar' : '▶ Reproducir'}
        </button>
        <input
          type="range"
          aria-label="Posición del libro"
          min={0}
          max={player.total}
          step={0.1}
          value={player.position}
          onChange={(e) => player.seek(+e.target.value)}
        />
        <small>
          {player.position.toFixed(1)} / {player.total.toFixed(1)} s
        </small>
        <audio key={bookId} id="ab-preview" aria-label="Escucha de frase" onPlay={player.stop} controls />
      </footer>
      <RerenderModal
        open={rerenderOpen}
        loading={rerenderLoading}
        plan={rerenderPlan}
        result={rerenderResult}
        includePending={rerenderPending}
        onTogglePending={(value) => {
          setRerenderPending(value)
          void runRerender(true, value)
        }}
        onPreview={() => void runRerender(true)}
        onRun={() => void runRerender(false)}
        onClose={() => setRerenderOpen(false)}
      />

      {project ? (
        <PronunciationModal
          open={pronunciationOpen}
          projectId={project.id}
          language={project.language}
          onClose={() => setPronunciationOpen(false)}
          onUpdate={updatePronunciation}
        />
      ) : null}

      <QAModal
        open={qaOpen}
        loading={qaLoading}
        report={qaReport}
        retries={qaRetries}
        onClose={() => setQaOpen(false)}
        onRun={() => void runQa()}
        onRetry={() => void runQa(true)}
        onJump={(id) => {
          const line = project?.clips.find((c) => c.id === id)
          if (line) {
            setQaOpen(false)
            pick(line)
            void navigate('Guion')
          }
        }}
      />

      <PreflightModal
        open={preflightOpen}
        loading={preflightLoading}
        report={preflightReport}
        onClose={() => setPreflightOpen(false)}
        onRun={() => void runPreflight()}
      />

      {project && readerOpen ? (
        <ReaderModal
          key={project.id}
          open={readerOpen}
          projectId={project.id}
          initialId={selectedClipId}
          onEdit={(id) => {
            const c = project.clips.find((line) => line.id === id)
            if (c) {
              setReaderOpen(false)
              pick(c)
              void navigate('Guion')
            }
          }}
          onClose={() => setReaderOpen(false)}
        />
      ) : null}

      <PackageModal
        open={packageOpen}
        loading={packageLoading}
        report={packageReport}
        onClose={() => setPackageOpen(false)}
        onRun={() => void runPackage()}
      />

      {importOpen ? (
        <div
          className="studio-overlay fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
          onClick={() => setImportOpen(false)}
        >
          <div
            className="studio-glass-strong studio-modal w-full max-w-2xl rounded-xl p-4 shadow-2xl"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="mb-2 flex items-center">
              <h2 className="text-sm font-semibold">Importar guion o libro</h2>
              <button
                type="button"
                onClick={() => setImportOpen(false)}
                className="ml-auto text-slate-500 hover:text-slate-200"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="mb-3 rounded-md border border-white/10 bg-white/[0.02] p-2">
              <p className="text-[11px] font-medium text-slate-300">EPUB o DOCX</p>
              <p className="mb-2 text-[10px] text-slate-500">
                Detecta capítulos y personajes, propone el elenco con voces ZONOS y crea el proyecto.
              </p>
              <div className="flex items-center gap-2">
                <input
                  type="file"
                  accept=".epub,.docx"
                  onChange={(event) => setBookFile(event.target.files?.[0] ?? null)}
                  className="min-w-0 flex-1 text-[11px] text-slate-400 file:mr-2 file:rounded-md file:border-0 file:bg-white/10 file:px-2 file:py-1 file:text-[11px] file:text-slate-200"
                />
                <button
                  type="button"
                  disabled={importing || !bookFile}
                  onClick={() => void importBookFile()}
                  className="flex shrink-0 items-center gap-1.5 rounded-md bg-sky-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-40"
                >
                  {importing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
                  Importar libro
                </button>
              </div>
            </div>
            <p className="mb-2 text-[11px] text-slate-500">
              Pega texto normal, un párrafo por línea, o JSON con <code>titulo</code>, <code>personajes</code>
              , <code>lineas</code> y <code>fondo</code>.
            </p>
            <textarea
              value={importText}
              onChange={(event) => setImportText(event.target.value)}
              rows={14}
              placeholder='{"titulo":"Mi historia","personajes":{"ana":{"nombre":"Ana","voz":"Ximena_es_F_1","lang":"es"}},"lineas":[{"tipo":"dialogo","personaje":"ana","texto":"Hola."}]}'
              className="w-full rounded-md border border-white/10 bg-black/40 p-2 font-mono text-[11px] text-slate-200 outline-none focus:border-sky-400/60"
            />
            <div className="mt-3 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setImportOpen(false)}
                className="rounded-md border border-white/10 px-3 py-1.5 text-xs text-slate-300 hover:bg-white/5"
              >
                Cancelar
              </button>
              <button
                type="button"
                disabled={importing || !importText.trim()}
                onClick={() => void importScript()}
                className="flex items-center gap-1.5 rounded-md bg-sky-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-40"
              >
                {importing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
                Importar texto o JSON
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  )
}
