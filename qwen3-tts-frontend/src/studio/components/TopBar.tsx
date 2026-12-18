import { AudioLines, BookOpen, ChevronDown, Download, FileJson, FileText, ListChecks, Loader2, Package, Plus, Power, Redo2, RefreshCw, ShieldCheck, Sparkles, Undo2, Wand2 } from 'lucide-react'
import { audioUrl, subtitlesUrl } from '../api'
import type { LoudnessPreset, RenderResult, StudioHealth, StudioProject, StudioProjectSummary } from '../types'

interface TopBarProps {
  projects: StudioProjectSummary[]
  project: StudioProject | null
  health: StudioHealth | null
  saving: boolean
  rendering: boolean
  generatingCount: number
  renderResult: RenderResult | null
  onSelectProject: (id: string) => void
  onNewProject: () => void
  onDemo: () => void
  onImport: () => void
  onGeneratePending: () => void
  onRender: () => void
  canUndo: boolean
  canRedo: boolean
  onUndo: () => void
  onRedo: () => void
  loudnessPresets: LoudnessPreset[]
  loudness: string
  onLoudness: (value: string) => void
  onPreflight: () => void
  onQa: () => void
  onPronunciation: () => void
  onRerender: () => void
  onPackage: () => void
  onReader: () => void
  startingZonos: boolean
  onStartZonos: () => void
}

export function TopBar({
  projects,
  project,
  health,
  saving,
  rendering,
  generatingCount,
  renderResult,
  onSelectProject,
  onNewProject,
  onDemo,
  onImport,
  onGeneratePending,
  onRender,
  canUndo,
  canRedo,
  onUndo,
  onRedo,
  loudnessPresets,
  loudness,
  onLoudness,
  onPreflight,
  onQa,
  onPronunciation,
  onRerender,
  onPackage,
  onReader,
  startingZonos,
  onStartZonos,
}: TopBarProps) {
  return (
    <header className="studio-glass studio-glass-bar z-20 flex flex-wrap shrink-0 items-center gap-3 p-3 max-h-[35vh] overflow-auto">
      <div className="flex shrink-0 items-center gap-2">
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-sky-400 to-violet-500 text-slate-950">
          <AudioLines className="h-4 w-4" />
        </div>
        <div className="leading-tight">
          <p className="whitespace-nowrap text-sm font-semibold tracking-tight text-white">AIbook Studio</p>
          <p className="hidden whitespace-nowrap text-[9px] uppercase tracking-widest text-slate-500 2xl:block">
            Editor de audio por texto
          </p>
        </div>
      </div>

      <div className="ml-2 flex items-center gap-1.5">
        <div className="relative">
          <select
            value={project?.id ?? ''}
            onChange={(event) => onSelectProject(event.target.value)}
            className="h-8 min-w-[190px] appearance-none rounded-md border border-white/10 bg-black/30 pl-2 pr-7 text-xs text-slate-200 outline-none focus:border-sky-400/60"
          >
            {projects.length === 0 ? <option value="">Sin proyectos</option> : null}
            {projects.map((item) => (
              <option key={item.id} value={item.id}>{item.title}</option>
            ))}
          </select>
          <ChevronDown className="pointer-events-none absolute right-2 top-2 h-4 w-4 text-slate-500" />
        </div>
        <button
          type="button"
          onClick={onNewProject}
          className="flex h-8 items-center gap-1 rounded-md border border-white/10 px-2 text-[11px] text-slate-300 hover:bg-white/5"
          title="Nuevo proyecto"
        >
          <Plus className="h-3.5 w-3.5" /> Nuevo
        </button>
        <button
          type="button"
          onClick={onImport}
          className="flex h-8 items-center gap-1 rounded-md border border-white/10 px-2 text-[11px] text-slate-300 hover:bg-white/5"
          title="Importar guion JSON o libro EPUB/DOCX"
        >
          <FileJson className="h-3.5 w-3.5" /> Importar
        </button>
        <button
          type="button"
          onClick={onDemo}
          className="flex h-8 items-center gap-1 rounded-md border border-white/10 px-2 text-[11px] text-slate-300 hover:bg-white/5"
          title="Cargar el proyecto demo"
        >
          Demo
        </button>
        <div className="ml-1 flex items-center gap-1 border-l border-white/10 pl-2">
          <button
            type="button"
            onClick={onUndo}
            disabled={!project || !canUndo}
            className="flex h-8 w-8 items-center justify-center rounded-md border border-white/10 text-slate-300 hover:bg-white/5 disabled:cursor-not-allowed disabled:opacity-35"
            title="Deshacer (Ctrl+Z)"
          >
            <Undo2 className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={onRedo}
            disabled={!project || !canRedo}
            className="flex h-8 w-8 items-center justify-center rounded-md border border-white/10 text-slate-300 hover:bg-white/5 disabled:cursor-not-allowed disabled:opacity-35"
            title="Rehacer (Ctrl+Shift+Z)"
          >
            <Redo2 className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      <div className="ml-auto flex flex-wrap items-center gap-2">
        <span className={`flex items-center gap-1.5 whitespace-nowrap text-[10px] ${health?.zonos.available ? 'text-emerald-400' : 'text-rose-400'}`}>
          <span className={`h-1.5 w-1.5 rounded-full ${health?.zonos.available ? 'bg-emerald-400' : 'bg-rose-400'}`} />
          ZONOS3 {health?.zonos.available ? 'conectado' : 'sin conexión'}
        </span>
        {!health?.zonos.available ? (
          <button
            type="button"
            onClick={onStartZonos}
            disabled={startingZonos}
            className="flex h-7 items-center gap-1 whitespace-nowrap rounded-md border border-amber-400/30 bg-amber-400/10 px-2 text-[10px] font-medium text-amber-300 hover:bg-amber-400/20 disabled:cursor-not-allowed disabled:opacity-50"
            title="Enciende ZONOS3-Mini en tu equipo"
          >
            {startingZonos ? <Loader2 className="h-3 w-3 animate-spin" /> : <Power className="h-3 w-3" />}
            {startingZonos ? 'Encendiendo…' : 'Encender ZONOS3'}
          </button>
        ) : null}
        <span className="hidden w-14 shrink-0 whitespace-nowrap text-right text-[10px] text-slate-500 2xl:block">
          {saving ? 'Guardando…' : ''}
        </span>
        <button
          type="button"
          onClick={onGeneratePending}
          disabled={!project || generatingCount > 0}
          className="flex h-8 items-center gap-1.5 whitespace-nowrap rounded-md border border-sky-400/30 bg-sky-400/10 px-2.5 text-[11px] font-medium text-sky-300 hover:bg-sky-400/20 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {generatingCount > 0 ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
          {generatingCount > 0 ? `Generando ${generatingCount}` : 'Generar pendientes'}
        </button>
        {loudnessPresets.length > 0 ? (
          <select
            value={loudness}
            onChange={(event) => onLoudness(event.target.value)}
            title="Sonoridad de la mezcla"
            className="h-8 max-w-[185px] appearance-none rounded-md border border-white/10 bg-black/30 px-2 text-[11px] text-slate-200 outline-none focus:border-sky-400/60"
          >
            {loudnessPresets.map((preset) => (
              <option key={preset.id} value={preset.id}>{preset.label}</option>
            ))}
          </select>
        ) : null}
        <button
          type="button"
          onClick={onRender}
          disabled={!project || rendering}
          title="Renderizar mezcla a WAV"
          className="flex h-8 items-center gap-1.5 whitespace-nowrap rounded-md bg-sky-500 px-2.5 text-[11px] font-semibold text-slate-950 hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {rendering ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Wand2 className="h-3.5 w-3.5" />}
          {rendering ? 'Mezclando…' : 'Renderizar'}
        </button>
        {project ? (
          <button
            type="button"
            onClick={onReader}
            className="flex h-8 items-center gap-1 whitespace-nowrap rounded-md border border-violet-400/30 bg-violet-400/10 px-2 text-[11px] font-medium text-violet-200 hover:bg-violet-400/20"
            title="Lector sincronizado: guion, personajes y emociones"
          >
            <BookOpen className="h-3.5 w-3.5" /> Lector
          </button>
        ) : null}
        {project ? (
          <a
            href={subtitlesUrl(project.id)}
            download={`${project.id}.srt`}
            className="flex h-8 items-center gap-1 rounded-md border border-white/10 px-2 text-[11px] text-slate-300 hover:bg-white/5"
            title="Exportar subtítulos SRT"
          >
            <FileText className="h-3.5 w-3.5" /> SRT
          </a>
        ) : null}
        {project ? (
          <button
            type="button"
            onClick={onRerender}
            className="flex h-8 w-8 items-center justify-center rounded-md border border-white/10 text-slate-300 hover:bg-white/5"
            title="Regenerar solo líneas cambiadas"
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </button>
        ) : null}
        {project ? (
          <button
            type="button"
            onClick={onPronunciation}
            className="flex h-8 w-8 items-center justify-center rounded-md border border-white/10 text-slate-300 hover:bg-white/5"
            title="Diccionario de pronunciación"
          >
            <BookOpen className="h-3.5 w-3.5" />
          </button>
        ) : null}
        {project ? (
          <button
            type="button"
            onClick={onQa}
            className="flex h-8 items-center gap-1 whitespace-nowrap rounded-md border border-white/10 px-2 text-[11px] text-slate-300 hover:bg-white/5"
            title="QA texto contra audio"
          >
            <ListChecks className="h-3.5 w-3.5" /> QA
          </button>
        ) : null}
        {project ? (
          <button
            type="button"
            onClick={onPreflight}
            className="flex h-8 items-center gap-1 whitespace-nowrap rounded-md border border-white/10 px-2 text-[11px] text-slate-300 hover:bg-white/5"
            title="Chequeo previo ACX"
          >
            <ShieldCheck className="h-3.5 w-3.5" /> ACX
          </button>
        ) : null}
        {project ? (
          <button
            type="button"
            onClick={onPackage}
            className="flex h-8 w-8 items-center justify-center rounded-md border border-white/10 text-slate-300 hover:bg-white/5"
            title="Exportar paquete con capítulos (M4B, MP3)"
          >
            <Package className="h-3.5 w-3.5" />
          </button>
        ) : null}
        {renderResult ? (
          <a
            href={audioUrl(renderResult.filename)}
            download={renderResult.filename}
            className="flex h-8 items-center gap-1 rounded-md border border-emerald-400/30 bg-emerald-400/10 px-2 text-[11px] text-emerald-300 hover:bg-emerald-400/20"
            title={`${renderResult.duration} s${typeof renderResult.lufs === 'number' ? ` · ${renderResult.lufs.toFixed(1)} LUFS · pico ${renderResult.peakDb?.toFixed(1)} dB` : ''}`}
          >
            <Download className="h-3.5 w-3.5" /> WAV
          </a>
        ) : null}
      </div>
    </header>
  )
}
