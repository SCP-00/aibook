export type TrackKind = 'voice' | 'ambience' | 'music' | 'sfx'
export type ClipType = 'dialogue' | 'narration' | 'thought' | 'ambience' | 'music' | 'sfx'
export type ClipStatus = 'idle' | 'generating' | 'ready' | 'stale' | 'error'

export interface StudioCharacter {
  referenceAudio?: string
  referenceText?: string
  id: string
  name: string
  voice: string
  language: string
  attitude: string
  speed: number
  color: string
  notes?: string
}

export interface StudioTrack {
  id: string
  name: string
  kind: TrackKind
  volume: number
  muted: boolean
  color?: string
}

export interface StudioClip {
  approved?: boolean
  pauseAfter?: number
  id: string
  trackId: string
  type: ClipType
  characterId?: string | null
  text: string
  voice?: string | null
  language?: string
  attitude?: string
  speed?: number
  seed?: number
  start: number
  sourceDuration: number
  trimStart: number
  trimEnd: number
  duration: number
  volume: number
  fadeIn: number
  fadeOut: number
  audio?: string | null
  peaks?: number[]
  status: ClipStatus
  error?: string | null
  generatedAt?: string
  locked?: boolean
  audioSignature?: string
}

export interface StudioChapter {
  id: string
  title: string
  start: number
}

export interface DuckingSettings {
  enabled: boolean
  amountDb: number
  attackMs: number
  releaseMs: number
  thresholdDb: number
}

export const DEFAULT_DUCKING: DuckingSettings = {
  enabled: false,
  amountDb: -12,
  attackMs: 80,
  releaseMs: 350,
  thresholdDb: -35,
}

export interface BookImportInfo {
  format: string
  stats: { chapters: number; characters: number; lines: number; words: number }
  warnings: string[]
}

export interface PronunciationEntry {
  id: string
  enabled?: boolean
  language?: string | null
  find?: string
  replace?: string
  matchCase?: boolean
  wholeWord?: boolean
  term?: string
  alias?: string
  word?: string
  phonemes?: string
}

export type PronunciationKind = 'rules' | 'aliases' | 'phonemes'

export interface PronunciationDictionary {
  rules: PronunciationEntry[]
  aliases: PronunciationEntry[]
  phonemes: PronunciationEntry[]
}

export interface PronunciationResponse {
  projectId: string
  pronunciation: PronunciationDictionary
  summary: { rules: number; aliases: number; phonemes: number; enabled: number; total: number }
}

export interface PronunciationPreview {
  projectId?: string
  original: string
  spoken: string
  changed: boolean
  matches: { kind: PronunciationKind; id: string; term: string; replacement: string; count: number }[]
}

export interface PronunciationScanChange {
  clipId: string
  original: string
  spoken: string
  matches: PronunciationPreview['matches']
}

export interface PronunciationScan {
  projectId: string
  changed: number
  changes: PronunciationScanChange[]
}

export type VoiceType = 'synthetic' | 'cloned'

export interface ComplianceSettings {
  enabled: boolean
  voiceType: VoiceType
  disclosure: string
  author: string
  publisher: string
  rights: string
  contact: string
}

export const DEFAULT_COMPLIANCE: ComplianceSettings = {
  enabled: true,
  voiceType: 'synthetic',
  disclosure: 'Este audiolibro fue narrado con voces sintéticas generadas por inteligencia artificial.',
  author: '',
  publisher: '',
  rights: '',
  contact: '',
}

export interface ComplianceSyntheticVoice {
  enabled: boolean
  voiceType: VoiceType
  label: string
  model: string
  generator: string
  disclosure: string
  notice: string
}

export interface ComplianceDocument {
  projectId?: string | null
  title: string
  author: string | null
  publisher: string | null
  rights: string | null
  contact: string | null
  language: string
  duration: number
  chapterCount: number
  syntheticVoice: ComplianceSyntheticVoice
  generatedAt: string
}

export interface ComplianceCheckItem {
  id: string
  label: string
  status: 'pass' | 'warn' | 'fail'
  target: string
  value: string
}

export interface ComplianceResponse {
  projectId: string
  compliance: ComplianceSettings
  notice: string
  metadata: ComplianceDocument
  check: { passed: boolean; enabled: boolean; checks: ComplianceCheckItem[]; warnings: string[] }
}

export interface ReaderLine {
  index: number
  id: string
  start: number
  duration: number
  end: number
  text: string
  type: ClipType
  characterId?: string | null
  speaker: string
  speakerColor: string
  emotion: string
  emotionLabel: string
  audio?: string | null
  status?: ClipStatus
}

export interface ReaderCharacter {
  id: string
  name: string
  color: string
  notes: string
}

export interface StudioReaderResponse {
  projectId: string
  title: string
  description: string
  language: string
  mix: { filename: string; url: string; duration: number } | null
  characters: ReaderCharacter[]
  lines: ReaderLine[]
  duration: number
}

export interface StudioProject {
  revision?: string
  id: string
  title: string
  description: string
  language: string
  characters: StudioCharacter[]
  tracks: StudioTrack[]
  clips: StudioClip[]
  chapters?: StudioChapter[]
  ducking?: DuckingSettings
  compliance?: ComplianceSettings
  pronunciation?: PronunciationDictionary
  import?: BookImportInfo
  lastRender?: { filename: string; url?: string; duration: number; lufs?: number } | null
  createdAt: string
  updatedAt: string
}

export interface StudioProjectSummary {
  id: string
  title: string
  description: string
  language: string
  updatedAt: string
  clipCount: number
  characterCount: number
  duration: number
  readyCount: number
}

export interface StudioVoice {
  name: string
  voice: string
  character: string
  language: string
  languageLabel: string
  gender: string
  genderCode: string
  style: string
  styleLabel: string
  label: string
}

export interface StudioHealth {
  ok: boolean
  zonos: { available: boolean; url: string; error?: string | null }
  voices: number
  projects: number
}

export interface StartZonosResult {
  started: boolean
  available: boolean
  script?: string
  message: string
}

export interface RenderResult {
  url: string
  filename: string
  duration: number
  size: number
  loudnessPreset?: string
  targetLufs?: number | null
  lufs?: number
  peakDb?: number
  rmsDb?: number
  gainDb?: number
  ducking?: DuckingSettings & { activeRatio?: number; minMusicGainDb?: number }
}

export interface LoudnessPreset {
  id: string
  label: string
  targetLufs: number | null
  peakDb: number | null
}

export interface StudioMeta {
  attitudes: { id: string; label: string; speed: number; volume: number }[]
  languages: { id: string; label: string }[]
  tracks: StudioTrack[]
  zonosUrl: string
  loudnessPresets: LoudnessPreset[]
}

export interface Chapter {
  index: number
  title: string
  start: number
  end: number
  duration: number
}

export interface PackageFile {
  name: string
  kind: string
  size: number
  url: string
}

export interface PackageReport {
  projectId: string
  title: string
  loudnessPreset?: string
  lufs?: number
  duration: number
  chapters: Chapter[]
  files: PackageFile[]
  compliance?: ComplianceDocument
  ffmpeg: boolean
  warnings: string[]
}

export interface PreflightCheck {
  id: string
  label: string
  value: string | number | null
  target: string
  status: 'pass' | 'warn' | 'fail'
  detail?: string
}

export interface PreflightMetrics {
  duration: number
  rmsDb: number
  peakDb: number
  lufs: number
  noiseFloorDb: number
  roomToneStart: number
  roomToneEnd: number
  sampleRate: number
  bitDepth: number | null
  channels: number | null
}

export interface PreflightReport {
  standard: string
  passed: boolean
  failed: string[]
  checks: PreflightCheck[]
  metrics: PreflightMetrics
  render?: RenderResult
}

export interface RerenderTarget {
  clipId: string
  text: string
  reason: string
  kind: 'changed' | 'pending'
  duration: number
  characters: number
  words: number
}

export interface RerenderSkipped {
  clipId: string
  text: string
  reason: string
  locked: boolean
}

export interface RerenderPlan {
  projectId: string
  includePending: boolean
  targets: RerenderTarget[]
  skipped: RerenderSkipped[]
  summary: {
    total: number
    changed: number
    pending: number
    unchanged: number
    locked: number
    toGenerate: number
    characters: number
    words: number
    audioSeconds: number
    estimatedGenerationSeconds: number
  }
}

export interface RerenderResult {
  projectId: string
  plan: RerenderPlan
  generated?: number
  errors?: { clipId: string; error: string }[]
  results?: { clipId: string; status: string }[]
  project?: StudioProject
}

export interface ClipTake {
  unverified?: boolean
  sha256?: string
  levelReport?: { inputLUFS: number; outputLUFS: number; gainDb: number; peakDb: number }
  id: string
  clipId: string
  audio: string
  label: string
  source: string
  createdAt: string
  status?: string
  duration?: number
  sourceDuration?: number
  voice?: string | null
  language?: string
  attitude?: string
  speed?: number
  seed?: number
  text?: string
}

export interface TakesResponse {
  projectId: string
  clipId: string
  activeTakeId: string | null
  takes: ClipTake[]
}

export interface QAClipResult {
  clipId: string
  text: string
  type: string
  audio?: string | null
  status: 'ok' | 'skipped' | 'truncated' | 'missing' | 'error' | 'mismatch'
  reason: string
  score: number
  expectedDuration: number
  actualDuration: number
  speechSeconds: number
  activeRatio: number
  wer?: number | null
}

export interface QAReport {
  projectId: string
  passed: boolean
  checked: number
  okCount: number
  issueCount: number
  counts: Record<string, number>
  werThreshold: number
  werChecked: number
  issues: QAClipResult[]
  clips: QAClipResult[]
}

export interface QARetry {
  clipId: string
  before: { status: string; score: number }
  after: { status: string; score: number } | null
  attempts: number
  improved: boolean
}

export interface QAResult {
  projectId: string
  report: QAReport
  retries: QARetry[]
}

export interface StudioHistory {
  canUndo: boolean
  canRedo: boolean
  index: number
  total: number
}

export const ATTITUDES = [
  { id: 'preocupacion', label: 'Preocupación' },
  { id: 'curiosidad', label: 'Curiosidad' },
  { id: 'neutral', label: 'Neutral' },
  { id: 'narracion', label: 'Narración' },
  { id: 'alegre', label: 'Alegre' },
  { id: 'emocionado', label: 'Emocionado' },
  { id: 'serio', label: 'Serio' },
  { id: 'triste', label: 'Triste' },
  { id: 'suspenso', label: 'Suspenso' },
  { id: 'miedo', label: 'Miedo' },
  { id: 'enojado', label: 'Enojado' },
  { id: 'susurro', label: 'Susurro' },
  { id: 'pensamiento', label: 'Pensamiento' },
]

export const LANGUAGES = [
  { id: 'es', label: 'Español' },
  { id: 'en', label: 'Inglés' },
  { id: 'ja', label: 'Japonés' },
  { id: 'zh', label: 'Chino' },
  { id: 'fr', label: 'Francés' },
  { id: 'de', label: 'Alemán' },
  { id: 'pt', label: 'Portugués' },
  { id: 'ko', label: 'Coreano' },
  { id: 'it', label: 'Italiano' },
  { id: 'hi', label: 'Hindi' },
  { id: 'te', label: 'Telugu' },
]

export const TRACK_HEIGHT = 92
