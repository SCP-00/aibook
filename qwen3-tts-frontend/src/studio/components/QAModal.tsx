import { CheckCircle2, ListChecks, Loader2, RefreshCw, RotateCcw, ShieldAlert, X } from 'lucide-react'
import type { QAReport, QARetry } from '../types'

interface QAModalProps {
  open: boolean
  loading: boolean
  report: QAReport | null
  retries: QARetry[]
  onClose: () => void
  onRun: () => void
  onRetry: () => void
  onJump: (id:string) => void
}

const STATUS_STYLE: Record<string, string> = {
  skipped: 'border-rose-400/30 bg-rose-400/10 text-rose-300',
  truncated: 'border-amber-400/30 bg-amber-400/10 text-amber-300',
  missing: 'border-slate-400/30 bg-slate-400/10 text-slate-300',
  error: 'border-rose-400/30 bg-rose-400/10 text-rose-300',
  mismatch: 'border-violet-400/30 bg-violet-400/10 text-violet-300',
  ok: 'border-emerald-400/30 bg-emerald-400/10 text-emerald-300',
}

const STATUS_LABEL: Record<string, string> = {
  skipped: 'Saltada',
  truncated: 'Truncada',
  missing: 'Sin audio',
  error: 'Error',
  mismatch: 'No coincide',
  ok: 'Bien',
}

export function QAModal({ open, loading, report, retries, onClose, onRun, onRetry, onJump }: QAModalProps) {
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
          <ListChecks className="h-4 w-4 text-sky-400" />
          <h2 className="text-sm font-semibold text-slate-100">QA texto contra audio</h2>
          {!loading && report ? (
            <span
              className={`ml-1 flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium ${
                report.passed
                  ? 'border-emerald-400/30 bg-emerald-400/10 text-emerald-300'
                  : 'border-amber-400/30 bg-amber-400/10 text-amber-300'
              }`}
            >
              {report.passed ? <CheckCircle2 className="h-3 w-3" /> : <ShieldAlert className="h-3 w-3" />}
              {report.passed ? 'Todo bien' : `${report.issueCount} con problemas`}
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
          <div className="flex items-center justify-center gap-2 py-12 text-xs text-slate-400">
            <Loader2 className="h-4 w-4 animate-spin text-sky-400" />
            Revisando texto contra audio…
          </div>
        ) : null}

        {!loading && !report ? (
          <p className="rounded-lg border border-rose-400/20 bg-rose-400/10 p-3 text-[11px] text-rose-300">
            No se pudo obtener el informe. Revisa la conexión con la API.
          </p>
        ) : null}

        {!loading && report ? (
          <div className="min-h-0 flex-1 space-y-3 overflow-y-auto pr-1">
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {[
                ['Revisados', `${report.checked}`],
                ['Bien', `${report.okCount}`],
                ['Con problemas', `${report.issueCount}`],
                ['WER máximo', `${(report.werThreshold * 100).toFixed(0)} %`],
              ].map(([label, value]) => (
                <div key={label} className="studio-card p-2">
                  <p className="text-[9px] uppercase tracking-widest text-slate-500">{label}</p>
                  <p className="mt-0.5 text-[12px] font-semibold text-slate-100">{value}</p>
                </div>
              ))}
            </div>

            {report.issues.length === 0 ? (
              <p className="rounded-lg border border-emerald-400/20 bg-emerald-400/10 p-3 text-[11px] text-emerald-300">
                Todos los clips de voz tienen audio completo para su texto.
              </p>
            ) : (
              <div className="space-y-1.5">
                {report.issues.map((issue) => (
                  <div key={issue.clipId} className="rounded-lg border border-white/5 bg-white/[0.02] px-2.5 py-2">
                    <button className="float-right text-sky-300" onClick={()=>onJump(issue.clipId)}>Ir a línea →</button>
                    <div className="flex items-center gap-2">
                      <span
                        className={`shrink-0 rounded-full border px-1.5 py-0.5 text-[9px] font-semibold uppercase ${
                          STATUS_STYLE[issue.status] ?? STATUS_STYLE.error
                        }`}
                      >
                        {STATUS_LABEL[issue.status] ?? issue.status}
                      </span>
                      <span className="truncate text-[11px] text-slate-300">{issue.text || 'Sin texto'}</span>
                      <span className="ml-auto shrink-0 font-mono text-[10px] text-slate-500">
                        {issue.speechSeconds.toFixed(1)} s / ~{issue.expectedDuration.toFixed(1)} s
                      </span>
                    </div>
                    <p className="mt-1 text-[10px] text-slate-500">
                      {issue.reason}
                      {issue.wer !== null && issue.wer !== undefined ? ` · WER ${(issue.wer * 100).toFixed(0)} %` : ''}
                    </p>
                  </div>
                ))}
              </div>
            )}

            {retries.length > 0 ? (
              <div className="rounded-lg border border-sky-400/20 bg-sky-400/5 p-2">
                <p className="mb-1 text-[10px] font-semibold uppercase tracking-widest text-sky-300">
                  Reintentos
                </p>
                {retries.map((item) => (
                  <p key={item.clipId} className="text-[10px] text-slate-400">
                    {item.clipId}: {item.attempts} intento(s) ·{' '}
                    {item.improved ? 'mejor toma guardada' : 'se conserva la toma anterior'} (
                    {STATUS_LABEL[item.before.status] ?? item.before.status}
                    {item.after ? ` → ${STATUS_LABEL[item.after.status] ?? item.after.status}` : ''})
                  </p>
                ))}
              </div>
            ) : null}
          </div>
        ) : null}

        <div className="mt-3 flex items-center justify-between gap-2">
          <p className="text-[10px] text-slate-500">
            Compara la duración de la voz con el texto. Si das transcripciones, también calcula WER.
          </p>
          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={onRetry}
              disabled={loading || !report || report.issueCount === 0}
              className="flex items-center gap-1.5 rounded-md border border-sky-400/30 bg-sky-400/10 px-3 py-1.5 text-[11px] text-sky-300 hover:bg-sky-400/20 disabled:opacity-40"
              title="Regenera los clips con problemas y guarda la mejor toma"
            >
              <RotateCcw className="h-3.5 w-3.5" /> Reintentar malos
            </button>
            <button
              type="button"
              onClick={onRun}
              disabled={loading}
              className="flex items-center gap-1.5 rounded-md border border-white/10 px-3 py-1.5 text-[11px] text-slate-300 hover:bg-white/5 disabled:opacity-40"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Revisar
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
