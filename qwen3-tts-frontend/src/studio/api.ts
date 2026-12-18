import type {
  PackageReport,
  PreflightReport,
  RenderResult,
  StudioClip,
  StudioCharacter,
  StudioHealth,
  StudioHistory,
  StudioMeta,
  StudioProject,
  StudioProjectSummary,
  StudioVoice,
  StudioReaderResponse,
  StartZonosResult,
  StudioChapter,
  DuckingSettings,
  Chapter,
  QAResult,
  RerenderResult,
  TakesResponse,
  PronunciationKind,
  PronunciationPreview,
  PronunciationResponse,
  PronunciationScan,
  ComplianceResponse,
  ComplianceSettings,
} from './types'

const BASE = (import.meta.env.VITE_STUDIO_API_URL as string | undefined) ?? '/studio-api'

const revisions = new Map<string, string | null>()
export interface WorkState {
  status?: 'running' | 'pausing' | 'paused' | 'finished'
  remaining: string[]
  done: number
  elapsed: number
  errors: Record<string, string>
  skipped: number
  total: number
}
export interface Direction {
  id: string
  label: string
  speed: number
  volume: number
  pause: number
  source: string
}
export interface Issue {
  id: string
  reason: string
  text: string
  index: number
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body && !(init.body instanceof Blob) ? { 'Content-Type': 'application/json' } : {}),
      ...init?.headers,
    },
  })
  if (!response.ok) {
    let detail = response.statusText
    try {
      const payload = await response.json()
      detail = typeof payload.detail === 'string' ? payload.detail : JSON.stringify(payload.detail ?? payload)
    } catch {
      // keep status text
    }
    throw new Error(detail || `Error ${response.status}`)
  }
  const versions = response.headers.get('X-Studio-Revisions')
  if (versions)
    for (const [id, revision] of Object.entries<string>(JSON.parse(versions))) revisions.set(id, revision)
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const audioUrl = (filename: string) => `${BASE}/api/audio/${filename}`

export const subtitlesUrl = (projectId: string, format: 'srt' | 'vtt' = 'srt') =>
  `${BASE}/api/projects/${projectId}/subtitles?format=${format}`

export const studioApi = {
  health: () => request<StudioHealth>('/api/health'),
  startZonos: () => request<StartZonosResult>('/api/zonos/start', { method: 'POST', body: '{}' }),
  meta: () => request<StudioMeta>('/api/meta'),
  voices: () => request<StudioVoice[]>('/api/voices'),
  projects: () => request<StudioProjectSummary[]>('/api/projects'),
  project: async (id: string) => {
    const book = await request<StudioProject>('/api/projects/' + id)
    revisions.set(id, book.revision ?? null)
    return book
  },
  issues: (id: string) => request<Issue[]>('/api/projects/' + id + '/issues'),
  queue: (id: string, action?: string, clipIds?: string[]) =>
    request<WorkState>(
      '/api/projects/' + id + '/queue',
      action ? { method: 'POST', body: JSON.stringify({ action, clipIds }) } : {},
    ),
  audition: async (id: string, characterId: string, text: string) =>
    (
      await request<{ audio: string }>('/api/projects/' + id + '/audition', {
        method: 'POST',
        body: JSON.stringify({ characterId, text }),
      })
    ).audio,
  direction: (id: string, clipId: string) =>
    request<Direction>('/api/projects/' + id + '/direction', {
      method: 'POST',
      body: JSON.stringify({ clipId }),
    }),
  reference: (id: string, cid: string, file: File, text: string) =>
    request<StudioCharacter>(
      '/api/projects/' + id + '/characters/' + cid + '/reference?text=' + encodeURIComponent(text),
      {
        method: 'POST',
        body: file,
        headers: { 'Content-Type': 'audio/wav' },
      },
    ),
  previewBook: (file: File) =>
    request<{
      title: string
      chapters: { title: string }[]
      characters: { name: string }[]
      stats: { lines: number }
    }>('/api/projects/import-book?preview=true&filename=' + encodeURIComponent(file.name), {
      method: 'POST',
      body: file,
    }),
  reader: (id: string) => request<StudioReaderResponse>(`/api/projects/${id}/reader`),
  createProject: (title: string, language = 'es') =>
    request<StudioProject>('/api/projects', { method: 'POST', body: JSON.stringify({ title, language }) }),
  demo: () => request<StudioProject>('/api/projects/demo', { method: 'POST', body: '{}' }),
  updateProject: (project: StudioProject) =>
    request<StudioProject>(`/api/projects/${project.id}`, {
      method: 'PUT',
      body: JSON.stringify({
        ...project,
        revision: revisions.has(project.id) ? revisions.get(project.id) : (project.revision ?? null),
      }),
    }),
  deleteProject: (id: string) => request<void>(`/api/projects/${id}`, { method: 'DELETE' }),
  importScript: (script: unknown, title?: string) =>
    request<StudioProject>('/api/projects/import-script', {
      method: 'POST',
      body: JSON.stringify({ script, title }),
    }),
  importBook: (file: File, title?: string) => {
    const query = new URLSearchParams({ filename: file.name })
    if (title) query.set('title', title)
    return request<StudioProject>(`/api/projects/import-book?${query.toString()}`, {
      method: 'POST',
      body: file,
      headers: { 'Content-Type': 'application/octet-stream' },
    })
  },
  addCharacter: (projectId: string, fields: Record<string, unknown>) =>
    request(`/api/projects/${projectId}/characters`, { method: 'POST', body: JSON.stringify(fields) }),
  updateCharacter: (projectId: string, characterId: string, fields: Record<string, unknown>) =>
    request(`/api/projects/${projectId}/characters/${characterId}`, {
      method: 'PATCH',
      body: JSON.stringify(fields),
    }),
  deleteCharacter: (projectId: string, characterId: string) =>
    request<void>(`/api/projects/${projectId}/characters/${characterId}`, { method: 'DELETE' }),
  addClip: (projectId: string, fields: Record<string, unknown>) =>
    request<StudioClip>(`/api/projects/${projectId}/clips`, { method: 'POST', body: JSON.stringify(fields) }),
  updateClip: (projectId: string, clipId: string, fields: Record<string, unknown>) =>
    request<StudioClip>(`/api/projects/${projectId}/clips/${clipId}`, {
      method: 'PATCH',
      body: JSON.stringify(fields),
    }),
  deleteClip: (projectId: string, clipId: string) =>
    request<void>(`/api/projects/${projectId}/clips/${clipId}`, { method: 'DELETE' }),
  generateClip: (projectId: string, clipId: string) =>
    request<StudioClip>(`/api/projects/${projectId}/clips/${clipId}/generate`, {
      method: 'POST',
      body: '{}',
    }),
  generateAll: (projectId: string, missingOnly = true) =>
    request<{ generated: number; errors: { clipId: string; error: string }[]; project: StudioProject }>(
      `/api/projects/${projectId}/generate`,
      { method: 'POST', body: JSON.stringify({ missingOnly }) },
    ),
  uploadAudio: (projectId: string, trackId: string, blob: Blob, start: number, name: string) =>
    request<StudioClip>(
      `/api/projects/${projectId}/audio?trackId=${encodeURIComponent(trackId)}&start=${start}&name=${encodeURIComponent(name)}`,
      { method: 'POST', body: blob, headers: { 'Content-Type': 'audio/wav' } },
    ),
  render: (projectId: string, loudness = 'none', ducking?: DuckingSettings, draft = false) =>
    request<RenderResult>(`/api/projects/${projectId}/render`, {
      method: 'POST',
      body: JSON.stringify({ loudness, ducking, draft }),
    }),
  splitClip: (projectId: string, clipId: string, at: number) =>
    request<{ left: StudioClip; right: StudioClip }>(`/api/projects/${projectId}/clips/${clipId}/split`, {
      method: 'POST',
      body: JSON.stringify({ at }),
    }),
  transferClip: (
    projectId: string,
    clipId: string,
    targetProjectId: string,
    mode: 'move' | 'copy' = 'move',
  ) =>
    request<{ mode: 'move' | 'copy'; clip: StudioClip }>(
      `/api/projects/${projectId}/clips/${clipId}/transfer`,
      { method: 'POST', body: JSON.stringify({ targetProjectId, mode }) },
    ),
  chapters: (projectId: string) =>
    request<{ projectId: string; chapters: Chapter[] }>(`/api/projects/${projectId}/chapters`),
  package: (projectId: string, loudness = 'none', chapters?: StudioChapter[], ducking?: DuckingSettings) =>
    request<PackageReport>(`/api/projects/${projectId}/package`, {
      method: 'POST',
      body: JSON.stringify({
        loudness,
        ...(chapters ? { chapters } : {}),
        ...(ducking ? { ducking } : {}),
      }),
    }),
  preflight: (projectId: string, loudness = 'none', ducking?: DuckingSettings) =>
    request<PreflightReport>(`/api/projects/${projectId}/preflight`, {
      method: 'POST',
      body: JSON.stringify(ducking ? { loudness, ducking } : { loudness }),
    }),
  ducking: (projectId: string) =>
    request<{ projectId: string; ducking: DuckingSettings }>(`/api/projects/${projectId}/ducking`),
  setDucking: (projectId: string, settings: Partial<DuckingSettings>) =>
    request<{ projectId: string; ducking: DuckingSettings }>(`/api/projects/${projectId}/ducking`, {
      method: 'PUT',
      body: JSON.stringify(settings),
    }),
  compliance: (projectId: string) => request<ComplianceResponse>(`/api/projects/${projectId}/compliance`),
  setCompliance: (projectId: string, settings: Partial<ComplianceSettings>) =>
    request<ComplianceResponse>(`/api/projects/${projectId}/compliance`, {
      method: 'PUT',
      body: JSON.stringify(settings),
    }),
  pronunciation: (projectId: string) =>
    request<PronunciationResponse>(`/api/projects/${projectId}/pronunciation`),
  addPronunciationEntry: (projectId: string, kind: PronunciationKind, fields: Record<string, unknown>) =>
    request<PronunciationResponse & { entry: unknown }>(`/api/projects/${projectId}/pronunciation/${kind}`, {
      method: 'POST',
      body: JSON.stringify(fields),
    }),
  updatePronunciationEntry: (
    projectId: string,
    kind: PronunciationKind,
    entryId: string,
    fields: Record<string, unknown>,
  ) =>
    request<PronunciationResponse & { entry: unknown }>(
      `/api/projects/${projectId}/pronunciation/${kind}/${entryId}`,
      {
        method: 'PATCH',
        body: JSON.stringify(fields),
      },
    ),
  deletePronunciationEntry: (projectId: string, kind: PronunciationKind, entryId: string) =>
    request<void>(`/api/projects/${projectId}/pronunciation/${kind}/${entryId}`, { method: 'DELETE' }),
  previewPronunciation: (projectId: string, text?: string, language?: string) =>
    request<PronunciationPreview | PronunciationScan>(`/api/projects/${projectId}/pronunciation/preview`, {
      method: 'POST',
      body: JSON.stringify({
        ...(text !== undefined ? { text } : {}),
        ...(language ? { language } : {}),
      }),
    }),
  exportLexicon: async (projectId: string, format: 'json' | 'pls' = 'json') => {
    const response = await fetch(`${BASE}/api/projects/${projectId}/pronunciation/export?format=${format}`)
    if (!response.ok) throw new Error(`No se pudo exportar el lexicón (${response.status})`)
    return response.text()
  },
  importLexicon: (projectId: string, file: File, merge = false) =>
    request<PronunciationResponse>(
      `/api/projects/${projectId}/pronunciation/import${merge ? '?merge=true' : ''}`,
      { method: 'POST', body: file, headers: { 'Content-Type': 'text/plain; charset=utf-8' } },
    ),
  rerender: (
    projectId: string,
    options: { preview?: boolean; includePending?: boolean; clipIds?: string[] },
  ) =>
    request<RerenderResult>(`/api/projects/${projectId}/rerender`, {
      method: 'POST',
      body: JSON.stringify({
        preview: options.preview ?? true,
        includePending: options.includePending ?? false,
        ...(options.clipIds ? { clipIds: options.clipIds } : {}),
      }),
    }),
  takes: (projectId: string, clipId: string) =>
    request<TakesResponse>(`/api/projects/${projectId}/clips/${clipId}/takes`),
  saveTake: (projectId: string, clipId: string, label?: string) =>
    request<TakesResponse & { take: unknown }>(`/api/projects/${projectId}/clips/${clipId}/takes`, {
      method: 'POST',
      body: JSON.stringify(label ? { label } : {}),
    }),
  activateTake: (projectId: string, clipId: string, takeId: string) =>
    request<TakesResponse & { clip: StudioClip }>(
      `/api/projects/${projectId}/clips/${clipId}/takes/${takeId}/activate`,
      { method: 'POST', body: '{}' },
    ),
  deleteTake: (projectId: string, clipId: string, takeId: string) =>
    request<void>(`/api/projects/${projectId}/clips/${clipId}/takes/${takeId}`, { method: 'DELETE' }),
  qa: (projectId: string, options?: { retry?: boolean; maxRetries?: number; werThreshold?: number }) =>
    request<QAResult>(`/api/projects/${projectId}/qa`, {
      method: 'POST',
      body: JSON.stringify({
        retry: options?.retry ?? false,
        ...(options?.maxRetries ? { maxRetries: options.maxRetries } : {}),
        ...(options?.werThreshold !== undefined ? { werThreshold: options.werThreshold } : {}),
      }),
    }),
  history: (projectId: string) => request<StudioHistory>(`/api/projects/${projectId}/history`),
  undo: (projectId: string) =>
    request<StudioProject>(`/api/projects/${projectId}/undo`, { method: 'POST', body: '{}' }),
  redo: (projectId: string) =>
    request<StudioProject>(`/api/projects/${projectId}/redo`, { method: 'POST', body: '{}' }),
}
