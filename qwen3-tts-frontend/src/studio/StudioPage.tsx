import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AudioLines, Loader2, Plus, X } from 'lucide-react'
import { toast } from 'sonner'
import { studioApi } from './api'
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
  const [project, setProject] = useState<StudioProject | null>(null)
  const [voices, setVoices] = useState<StudioVoice[]>([])
  const [health, setHealth] = useState<StudioHealth | null>(null)
  const [selectedClipId, setSelectedClipId] = useState<string | null>(null)
  const [selectedCharacterId, setSelectedCharacterId] = useState<string | null>(null)
  const [selectedChapterId, setSelectedChapterId] = useState<string | null>(null)
  const [takesInfo, setTakesInfo] = useState<TakesResponse | null>(null)
  const [takesVersion, setTakesVersion] = useState(0)
  const [pps, setPps] = useState(64)
  const [generatingIds, setGeneratingIds] = useState<Set<string>>(new Set())
  const [saving, setSaving] = useState(false)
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
  const readyRef = useRef(false)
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
        return
      }
      for (let attempt = 0; attempt < 10; attempt += 1) {
        await new Promise((resolve) => setTimeout(resolve, 2000))
        const refreshed = await studioApi.health()
        setHealth(refreshed)
        if (refreshed.zonos.available) {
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
    studioApi.takes(project.id, selectedClipId)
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
        const [healthData, voiceData, list, metaData] = await Promise.all([
          studioApi.health(),
          studioApi.voices(),
          studioApi.projects(),
          studioApi.meta(),
        ])
        if (cancelled) return
        setHealth(healthData)
        setVoices(voiceData)
        setProjects(list)
        setMeta(metaData)
        let first: StudioProject
        if (list.length > 0) {
          first = await studioApi.project(list[0].id)
        } else {
          try {
            first = await studioApi.demo()
          } catch {
            first = await studioApi.createProject('Mi primer audiolibro')
          }
        }
        if (cancelled) return
        readyRef.current = true
        setProject(first)
        setSelectedClipId(first.clips[0]?.id ?? null)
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
  }, [])

  useEffect(() => {
    if (!project || !readyRef.current) return
    setSaving(true)
    const timer = setTimeout(async () => {
      try {
        await studioApi.updateProject(project)
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo guardar el proyecto')
      } finally {
        setSaving(false)
      }
    }, 700)
    return () => clearTimeout(timer)
  }, [project])

  const updateClip = useCallback((clipId: string, fields: Partial<StudioClip>) => {
    setProject((prev) => {
      if (!prev) return prev
      return {
        ...prev,
        clips: prev.clips.map((clip) => {
          if (clip.id !== clipId) return clip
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
          const audioChanged = ['text', 'voice', 'language', 'speed', 'seed', 'attitude'].some((key) => key in fields)
          if (audioChanged && next.audio && next.status === 'ready') next.status = 'stale'
          return next
        }),
      }
    })
  }, [])

  const updateCharacter = useCallback((characterId: string, fields: Partial<StudioCharacter>) => {
    setProject((prev) => prev ? {
      ...prev,
      characters: prev.characters.map((character) => (
        character.id === characterId ? { ...character, ...fields } : character
      )),
    } : prev)
  }, [])

  const updateTrack = useCallback((trackId: string, fields: Partial<StudioTrack>) => {
    setProject((prev) => prev ? {
      ...prev,
      tracks: prev.tracks.map((track) => (track.id === trackId ? { ...track, ...fields } : track)),
    } : prev)
  }, [])

  const updateDucking = useCallback((fields: Partial<DuckingSettings>) => {
    setProject((prev) => prev ? {
      ...prev,
      ducking: { ...DEFAULT_DUCKING, ...(prev.ducking ?? {}), ...fields },
    } : prev)
  }, [])

  const updateCompliance = useCallback((fields: Partial<ComplianceSettings>) => {
    setProject((prev) => prev ? {
      ...prev,
      compliance: { ...DEFAULT_COMPLIANCE, ...(prev.compliance ?? {}), ...fields },
    } : prev)
  }, [])

  const updatePronunciation = useCallback((pronunciation: PronunciationDictionary) => {
    setProject((prev) => prev ? { ...prev, pronunciation } : prev)
  }, [])

  const addChapter = useCallback((at?: number) => {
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
    setProject((prev) => prev ? {
      ...prev,
      chapters: [...(prev.chapters ?? []), chapter].sort((a, b) => a.start - b.start),
    } : prev)
    setSelectedChapterId(chapter.id)
    setSelectedClipId(null)
    setSelectedCharacterId(null)
    toast.success(`Capítulo marcado en ${start.toFixed(1)} s`)
  }, [player.position, project])

  const updateChapter = useCallback((chapterId: string, fields: Partial<StudioChapter>) => {
    setProject((prev) => {
      if (!prev) return prev
      const chapters = (prev.chapters ?? [])
        .map((chapter) => (chapter.id === chapterId ? { ...chapter, ...fields } : chapter))
        .sort((a, b) => a.start - b.start)
      return { ...prev, chapters }
    })
  }, [])

  const deleteChapter = useCallback((chapterId: string) => {
    setProject((prev) => prev ? {
      ...prev,
      chapters: (prev.chapters ?? []).filter((chapter) => chapter.id !== chapterId),
    } : prev)
    if (selectedChapterId === chapterId) setSelectedChapterId(null)
    toast.success('Capítulo eliminado')
  }, [selectedChapterId])

  const createLine = useCallback(async (character: StudioCharacter, trackId = 'track_voice', start?: number) => {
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
      setProject((prev) => prev ? { ...prev, clips: [...prev.clips, clip] } : prev)
      setSelectedClipId(clip.id)
      setSelectedCharacterId(character.id)
      setSelectedChapterId(null)
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo añadir la línea')
    }
  }, [player.position, project])

  const addLine = useCallback(async (trackId = 'track_voice', start?: number) => {
    if (!project) return
    let character = project.characters.find((item) => item.id === selectedCharacterId) ?? project.characters[0]
    if (!character) {
      try {
        character = await studioApi.addCharacter(project.id, {
          name: 'Narrador',
          voice: DEFAULT_VOICES[project.language] ?? DEFAULT_VOICES.es,
          language: project.language,
          attitude: 'narracion',
          speed: 1,
          color: COLORS[0],
        }) as StudioCharacter
        setProject((prev) => prev ? { ...prev, characters: [...prev.characters, character as StudioCharacter] } : prev)
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'No se pudo crear el personaje')
        return
      }
    }
    if (!character) return
    await createLine(character, trackId, start)
  }, [createLine, project, selectedCharacterId])

  const addLineForCharacter = useCallback(async (characterId: string) => {
    if (!project) return
    const character = project.characters.find((item) => item.id === characterId)
    if (character) await createLine(character)
  }, [createLine, project])

  const addCharacter = useCallback(async () => {
    if (!project) return
    try {
      const created = await studioApi.addCharacter(project.id, {
        name: `Personaje ${project.characters.length + 1}`,
        voice: DEFAULT_VOICES[project.language] ?? DEFAULT_VOICES.es,
        language: project.language,
        attitude: 'neutral',
        speed: 1,
        color: COLORS[project.characters.length % COLORS.length],
      }) as StudioCharacter
      setProject((prev) => prev ? { ...prev, characters: [...prev.characters, created] } : prev)
      setSelectedCharacterId(created.id)
      setSelectedClipId(null)
      setSelectedChapterId(null)
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo crear el personaje')
    }
  }, [project])

  const assignVoice = useCallback((voice: string) => {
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
  }, [selectedCharacterId, selectedClipId, updateCharacter, updateClip])

  const generateClip = useCallback(async (clipId: string) => {
    if (!project) return
    const clip = project.clips.find((item) => item.id === clipId)
    if (!clip || !clip.text.trim()) {
      toast.error('La línea no tiene texto')
      return
    }
    setGeneratingIds((prev) => new Set(prev).add(clipId))
    try {
      const updated = await studioApi.generateClip(project.id, clipId)
      setProject((prev) => prev ? {
        ...prev,
        clips: prev.clips.map((item) => (item.id === clipId ? updated : item)),
      } : prev)
      if (updated.status === 'error') {
        toast.error(updated.error ?? 'ZONOS3 no pudo generar el audio')
      } else {
        toast.success('Audio generado')
      }
      setTakesVersion((value) => value + 1)
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo generar el audio')
    } finally {
      setGeneratingIds((prev) => {
        const next = new Set(prev)
        next.delete(clipId)
        return next
      })
    }
  }, [project])

  const generatePending = useCallback(async () => {
    if (!project) return
    const pending = project.clips.filter((clip) => clip.text.trim() && clip.status !== 'ready')
    if (pending.length === 0) {
      toast.info('No hay líneas pendientes')
      return
    }
    for (const clip of pending) {
      await generateClip(clip.id)
    }
    toast.success(`Generación terminada: ${pending.length} líneas`)
  }, [generateClip, project])

  const render = useCallback(async () => {
    if (!project) return
    setRendering(true)
    try {
      const result = await studioApi.render(project.id, loudness, project.ducking)
      setRenderResult(result)
      const loudnessText = typeof result.lufs === 'number' ? ` · ${result.lufs.toFixed(1)} LUFS` : ''
      const duckText = result.ducking?.enabled ? ` · ducking ${result.ducking.amountDb} dB` : ''
      toast.success(`Mezcla lista: ${result.duration.toFixed(1)} s${loudnessText}${duckText}`)
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo renderizar')
    } finally {
      setRendering(false)
    }
  }, [loudness, project])

  const runPreflight = useCallback(async () => {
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
  }, [loudness, project])

  const runRerender = useCallback(async (preview: boolean, includePending = rerenderPending) => {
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
          readyRef.current = true
          setProject(result.project)
        }
        setTakesVersion((value) => value + 1)
        const errors = result.errors?.length ?? 0
        toast.success(`Regeneradas ${result.generated ?? 0} líneas${errors ? ` · ${errors} errores` : ''}`)
      }
    } catch (error) {
      if (preview) setRerenderPlan(null)
      toast.error(error instanceof Error ? error.message : 'No se pudo regenerar')
    } finally {
      setRerenderLoading(false)
    }
  }, [project, rerenderPending])

  const runQa = useCallback(async (retry = false) => {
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
        readyRef.current = true
        setProject(refreshed)
      } else if (!retry) {
        toast.success(result.report.passed
          ? 'QA: todos los clips están bien'
          : `QA: ${result.report.issueCount} clips con problemas`)
      }
    } catch (error) {
      if (!retry) setQaReport(null)
      toast.error(error instanceof Error ? error.message : 'No se pudo ejecutar el QA')
    } finally {
      setQaLoading(false)
    }
  }, [project])

  const runPackage = useCallback(async () => {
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
  }, [loudness, project])

  const upload = useCallback(async (trackId: string, file: File, start: number) => {
    if (!project) return
    try {
      const wav = await fileToWav(file)
      const clip = await studioApi.uploadAudio(project.id, trackId, wav, start, file.name)
      setProject((prev) => prev ? { ...prev, clips: [...prev.clips, clip] } : prev)
      setSelectedClipId(clip.id)
      toast.success('Audio añadido a la pista')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo subir el audio')
    }
  }, [project])

  const replaceAudio = useCallback(async (clipId: string, file: File) => {
    if (!project) return
    const clip = project.clips.find((item) => item.id === clipId)
    if (!clip) return
    try {
      const wav = await fileToWav(file)
      const created = await studioApi.uploadAudio(project.id, clip.trackId, wav, clip.start, file.name)
      await studioApi.deleteClip(project.id, clipId)
      setProject((prev) => prev ? {
        ...prev,
        clips: prev.clips.map((item) => (item.id === clipId ? created : item)),
      } : prev)
      setSelectedClipId(created.id)
      toast.success('Audio reemplazado')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo reemplazar el audio')
    }
  }, [project])

  const duplicateClip = useCallback(async (clip: StudioClip) => {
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
      setProject((prev) => prev ? { ...prev, clips: [...prev.clips, created] } : prev)
      setSelectedClipId(created.id)
      toast.success('Línea duplicada. Genera su audio.')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo duplicar')
    }
  }, [project])

  const splitClipAt = useCallback(async (clipId: string, at: number) => {
    if (!project) return
    try {
      const result = await studioApi.splitClip(project.id, clipId, at)
      setProject((prev) => prev ? {
        ...prev,
        clips: prev.clips.map((item) => (item.id === clipId ? result.left : item)).concat(result.right),
      } : prev)
      setSelectedClipId(result.right.id)
      toast.success('Clip dividido')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo dividir el clip')
    }
  }, [project])

  const deleteClip = useCallback(async (clipId: string) => {
    if (!project) return
    try {
      await studioApi.deleteClip(project.id, clipId)
      setProject((prev) => prev ? { ...prev, clips: prev.clips.filter((item) => item.id !== clipId) } : prev)
      if (selectedClipId === clipId) setSelectedClipId(null)
      toast.success('Clip eliminado')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo eliminar')
    }
  }, [project, selectedClipId])

  const deleteCharacter = useCallback(async (characterId: string) => {
    if (!project) return
    try {
      await studioApi.deleteCharacter(project.id, characterId)
      setProject((prev) => prev ? {
        ...prev,
        characters: prev.characters.filter((item) => item.id !== characterId),
        clips: prev.clips.map((clip) => (
          clip.characterId === characterId ? { ...clip, characterId: null } : clip
        )),
      } : prev)
      if (selectedCharacterId === characterId) setSelectedCharacterId(null)
      toast.success('Personaje eliminado')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo eliminar')
    }
  }, [project, selectedCharacterId])

  const selectProject = useCallback(async (id: string) => {
    if (!id || id === project?.id) return
    try {
      const next = await studioApi.project(id)
      readyRef.current = true
      setProject(next)
      setSelectedClipId(next.clips[0]?.id ?? null)
      setSelectedCharacterId(next.characters[0]?.id ?? null)
      setSelectedChapterId(null)
      setRenderResult(null)
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo abrir el proyecto')
    }
  }, [project?.id])

  const newProject = useCallback(async () => {
    const title = window.prompt('Nombre del proyecto', 'Nuevo audiolibro')
    if (!title) return
    try {
      const created = await studioApi.createProject(title, project?.language ?? 'es')
      readyRef.current = true
      setProject(created)
      setSelectedClipId(null)
      setSelectedCharacterId(null)
      setSelectedChapterId(null)
      setRenderResult(null)
      await refreshProjects()
      toast.success('Proyecto creado')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo crear el proyecto')
    }
  }, [project?.language, refreshProjects])

  const loadDemo = useCallback(async () => {
    try {
      const demo = await studioApi.demo()
      readyRef.current = true
      setProject(demo)
      setSelectedClipId(demo.clips[0]?.id ?? null)
      setSelectedCharacterId(demo.characters[0]?.id ?? null)
      setSelectedChapterId(null)
      setRenderResult(null)
      await refreshProjects()
      toast.success('Demo cargada')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo cargar la demo')
    }
  }, [refreshProjects])

  const restoreHistory = useCallback(async (direction: 'undo' | 'redo') => {
    if (!project) return
    try {
      const restored = direction === 'undo'
        ? await studioApi.undo(project.id)
        : await studioApi.redo(project.id)
      readyRef.current = true
      setProject(restored)
      setSelectedClipId((current) => (
        current && restored.clips.some((clip) => clip.id === current) ? current : restored.clips[0]?.id ?? null
      ))
      setSelectedCharacterId((current) => (
        current && restored.characters.some((character) => character.id === current)
          ? current
          : restored.characters[0]?.id ?? null
      ))
      void refreshHistory(restored.id)
      toast.success(direction === 'undo' ? 'Cambio deshecho' : 'Cambio rehecho')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo cambiar el historial')
    }
  }, [project, refreshHistory])

  const transferClipTo = useCallback(async (clipId: string, targetProjectId: string, mode: 'move' | 'copy') => {
    if (!project || targetProjectId === project.id) return
    try {
      await studioApi.transferClip(project.id, clipId, targetProjectId, mode)
      if (mode === 'move') {
        setProject((prev) => prev ? { ...prev, clips: prev.clips.filter((item) => item.id !== clipId) } : prev)
        if (selectedClipId === clipId) setSelectedClipId(null)
      }
      await refreshProjects()
      const target = projects.find((item) => item.id === targetProjectId)
      toast.success(mode === 'copy'
        ? `Clip copiado a ${target?.title ?? 'otro proyecto'}`
        : `Clip movido a ${target?.title ?? 'otro proyecto'}`)
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo mover el clip')
    }
  }, [project, projects, refreshProjects, selectedClipId])

  const importScript = useCallback(async () => {
    setImporting(true)
    try {
      const parsed = JSON.parse(importText)
      const created = await studioApi.importScript(parsed)
      readyRef.current = true
      setProject(created)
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
  }, [importText, refreshProjects])

  const importBookFile = useCallback(async () => {
    if (!bookFile) return
    setImporting(true)
    try {
      const created = await studioApi.importBook(bookFile)
      readyRef.current = true
      setProject(created)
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
  }, [bookFile, refreshProjects])

  const saveTake = useCallback(async (clipId: string, label?: string) => {
    if (!project) return
    try {
      const data = await studioApi.saveTake(project.id, clipId, label)
      setTakesInfo(data)
      setTakesVersion((value) => value + 1)
      toast.success('Toma guardada')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'No se pudo guardar la toma')
    }
  }, [project])

  const activateTake = useCallback(async (clipId: string, takeId: string) => {
    if (!project) return
    try {
      const result = await studioApi.activateTake(project.id, clipId, takeId)
      setProject((prev) => prev ? {
        ...prev,
        clips: prev.clips.map((item) => (item.id === clipId ? result.clip : item)),
      } : prev)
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
  }, [project])

  const deleteTake = useCallback(async (clipId: string, takeId: string) => {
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
  }, [project])

  const previewClip = useCallback((clip: StudioClip) => {
    player.seek(clip.start)
    void player.play(clip.start)
  }, [player])

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null
      const tag = target?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || target?.isContentEditable) return
      if (readerOpen) return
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
        if (clip && player.position > clip.start + 0.05 && player.position < clip.start + clip.duration - 0.05) {
          event.preventDefault()
          void splitClipAt(selectedClipId, player.position)
        }
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [deleteChapter, deleteClip, player, project, readerOpen, restoreHistory, selectedChapterId, selectedClipId, splitClipAt])

  if (loading) {
    return (
      <div className="studio-shell flex h-screen items-center justify-center text-slate-300">
        <Loader2 className="mr-2 h-5 w-5 animate-spin text-sky-400" /> Cargando AIbook Studio…
      </div>
    )
  }

  return (
    <div className="studio-shell flex h-screen flex-col overflow-hidden text-slate-100">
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
        onPronunciation={() => setPronunciationOpen(true)}
        onRerender={() => void runRerender(true)}
        onPackage={() => void runPackage()}
        onReader={() => setReaderOpen(true)}
        startingZonos={startingZonos}
        onStartZonos={() => void startZonos()}
      />

      {project ? (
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

      {project ? (
        <div className="flex min-h-0 flex-1">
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
            takes={selectedClip && takesInfo?.clipId === selectedClip.id ? (takesInfo.takes as ClipTake[]) : []}
            activeTakeId={selectedClip && takesInfo?.clipId === selectedClip.id ? takesInfo.activeTakeId : null}
            onSaveTake={(clipId, label) => void saveTake(clipId, label)}
            onActivateTake={(clipId, takeId) => void activateTake(clipId, takeId)}
            onDeleteTake={(clipId, takeId) => void deleteTake(clipId, takeId)}
          />
        </div>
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

      <footer className="studio-glass studio-glass-bar flex h-7 shrink-0 items-center gap-3 px-3 text-[10px] text-slate-500">
        <span>{project?.id ?? 'sin proyecto'}</span>
        <span>{project?.clips.length ?? 0} clips</span>
        <span>{player.total.toFixed(1)} s</span>
        <span className="ml-auto font-mono">CLI: python studio/cli.py show {project?.id ?? '<id>'}</span>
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
      />

      <PreflightModal
        open={preflightOpen}
        loading={preflightLoading}
        report={preflightReport}
        onClose={() => setPreflightOpen(false)}
        onRun={() => void runPreflight()}
      />

      {project ? (
        <ReaderModal
          open={readerOpen}
          projectId={project.id}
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
              O pega un guion JSON estilo Wattpad: <code>titulo</code>, <code>personajes</code>, <code>lineas</code> y <code>fondo</code>.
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
                Importar JSON
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  )
}
