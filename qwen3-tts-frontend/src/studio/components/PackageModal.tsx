import { Download, FileAudio, ListMusic, Loader2, Package, RefreshCw, ShieldCheck, X } from 'lucide-react'
import { formatShort } from '../audio'
import type { PackageReport } from '../types'

interface PackageModalProps {
  open: boolean
  loading: boolean
  report: PackageReport | null
  onClose: () => void
  onRun: () => void
}

function formatBytes(size: number): string {
  if (size >= 1024 * 1024) return `${(size / (1024 * 1024)).toFixed(1)} MB`
  if (size >= 1024) return `${(size / 1024).toFixed(0)} kB`
  return `${size} B`
}

const KIND_STYLE: Record<string, string> = {
  m4b: 'border-violet-400/30 bg-violet-400/10 text-violet-300',
  mp3: 'border-sky-400/30 bg-sky-400/10 text-sky-300',
  wav: 'border-amber-400/30 bg-amber-400/10 text-amber-300',
  json: 'border-emerald-400/30 bg-emerald-400/10 text-emerald-300',
  txt: 'border-slate-400/30 bg-slate-400/10 text-slate-300',
}

export function PackageModal({ open, loading, report, onClose, onRun }: PackageModalProps) {
  if (!open) return null
  return (
    <div
      className="studio-overlay fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="studio-glass-strong studio-modal flex max-h-[85vh] w-full max-w-2xl flex-col rounded-xl p-4 shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="mb-3 flex items-center gap-2">
          <Package className="h-4 w-4 text-sky-400" />
          <h2 className="text-sm font-semibold text-slate-100">Paquete de audiolibro</h2>
          {!loading && report ? (
            <span className="ml-1 rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-slate-400">
              {report.chapters.length} capítulos · {formatShort(report.duration)}
            </span>
          ) : null}
          <button
            type="button"
            onClick={onClose}
            className="ml-auto text-slate-500 hover:text-slate-200"
            title="Cerrar"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {loading ? (
          <div className="flex flex-col items-center justify-center gap-2 py-12 text-xs text-slate-400">
            <Loader2 className="h-5 w-5 animate-spin text-sky-400" />
            Generando M4B, MP3 y capítulos…
          </div>
        ) : null}

        {!loading && !report ? (
          <p className="rounded-lg border border-rose-400/20 bg-rose-400/10 p-3 text-[11px] text-rose-300">
            No se pudo generar el paquete. Revisa la conexión con la API y que el proyecto tenga audio.
          </p>
        ) : null}

        {!loading && report ? (
          <div className="min-h-0 flex-1 space-y-3 overflow-y-auto pr-1">
            {report.warnings.length > 0 ? (
              <div className="space-y-1 rounded-lg border border-amber-400/20 bg-amber-400/10 p-2.5">
                {report.warnings.map((warning) => (
                  <p key={warning} className="text-[10px] text-amber-200">{warning}</p>
                ))}
              </div>
            ) : null}

            {report.compliance?.syntheticVoice?.notice ? (
              <div className="rounded-lg border border-emerald-400/20 bg-emerald-400/5 p-2.5">
                <p className="mb-1 flex items-center gap-1.5 text-[10px] uppercase tracking-widest text-emerald-300">
                  <ShieldCheck className="h-3 w-3" /> {report.compliance.syntheticVoice.label}
                </p>
                <p className="text-[10px] leading-relaxed text-slate-300">
                  {report.compliance.syntheticVoice.notice}
                </p>
              </div>
            ) : null}

            <div>
              <p className="mb-1.5 flex items-center gap-1.5 text-[10px] uppercase tracking-widest text-slate-500">
                <ListMusic className="h-3 w-3" /> Capítulos
              </p>
              <div className="space-y-1">
                {report.chapters.map((chapter) => (
                  <div
                    key={chapter.index}
                    className="flex items-center gap-2 rounded-lg border border-white/5 bg-white/[0.02] px-2.5 py-1.5"
                  >
                    <span className="w-5 text-right font-mono text-[10px] text-slate-500">{chapter.index}</span>
                    <span className="truncate text-[11px] text-slate-200">{chapter.title}</span>
                    <span className="ml-auto shrink-0 font-mono text-[10px] text-slate-500">
                      {formatShort(chapter.start)} → {formatShort(chapter.end)}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <p className="mb-1.5 flex items-center gap-1.5 text-[10px] uppercase tracking-widest text-slate-500">
                <FileAudio className="h-3 w-3" /> Archivos
              </p>
              <div className="space-y-1">
                {report.files.map((file) => (
                  <a
                    key={file.name}
                    href={file.url}
                    download={file.name}
                    className="studio-lift flex items-center gap-2 rounded-lg border border-white/5 bg-white/[0.02] px-2.5 py-1.5 hover:border-sky-400/40 hover:bg-sky-400/10"
                  >
                    <span
                      className={`shrink-0 rounded-full border px-1.5 py-0.5 text-[9px] font-semibold uppercase ${
                        KIND_STYLE[file.kind] ?? KIND_STYLE.mp3
                      }`}
                    >
                      {file.kind}
                    </span>
                    <span className="truncate font-mono text-[10px] text-slate-300">{file.name}</span>
                    <span className="ml-auto shrink-0 text-[10px] text-slate-500">{formatBytes(file.size)}</span>
                    <Download className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                  </a>
                ))}
              </div>
            </div>
          </div>
        ) : null}

        <div className="mt-3 flex items-center justify-between gap-2">
          <p className="text-[10px] text-slate-500">
            Incluye chapters.json, M4B, MP3 con capítulos, metadatos de cumplimiento y aviso de voz sintética.
          </p>
          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={onRun}
              disabled={loading}
              className="flex items-center gap-1.5 rounded-md border border-white/10 px-3 py-1.5 text-[11px] text-slate-300 hover:bg-white/5 disabled:opacity-40"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Generar de nuevo
            </button>
            <button
              type="button"
              onClick={onClose}
              className="rounded-md bg-sky-500 px-3 py-1.5 text-[11px] font-semibold text-slate-950 hover:bg-sky-400"
            >
              Cerrar
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
