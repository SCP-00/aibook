import { CheckCircle2, Loader2, RefreshCw, ShieldAlert, ShieldCheck, X } from 'lucide-react'
import type { PreflightReport } from '../types'

interface PreflightModalProps {
  open: boolean
  loading: boolean
  report: PreflightReport | null
  onClose: () => void
  onRun: () => void
}

const STATUS_STYLE: Record<string, string> = {
  pass: 'border-emerald-400/30 bg-emerald-400/10 text-emerald-300',
  warn: 'border-amber-400/30 bg-amber-400/10 text-amber-300',
  fail: 'border-rose-400/30 bg-rose-400/10 text-rose-300',
}

const STATUS_LABEL: Record<string, string> = {
  pass: 'OK',
  warn: 'Aviso',
  fail: 'Falla',
}

function formatValue(value: string | number | null, suffix = ''): string {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'number') return `${Number.isInteger(value) ? value : value.toFixed(2)}${suffix}`
  return `${value}${suffix}`
}

export function PreflightModal({ open, loading, report, onClose, onRun }: PreflightModalProps) {
  if (!open) return null
  const metrics = report?.metrics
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
          <ShieldCheck className="h-4 w-4 text-sky-400" />
          <h2 className="text-sm font-semibold text-slate-100">Preflight ACX</h2>
          {!loading && report ? (
            <span
              className={`ml-1 flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium ${
                report.passed
                  ? 'border-emerald-400/30 bg-emerald-400/10 text-emerald-300'
                  : 'border-rose-400/30 bg-rose-400/10 text-rose-300'
              }`}
            >
              {report.passed ? <CheckCircle2 className="h-3 w-3" /> : <ShieldAlert className="h-3 w-3" />}
              {report.passed ? 'Pasa' : `No pasa (${report.failed.length})`}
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
            <Loader2 className="h-4 w-4 animate-spin text-sky-400" /> Analizando la mezcla…
          </div>
        ) : null}

        {!loading && !report ? (
          <p className="rounded-lg border border-rose-400/20 bg-rose-400/10 p-3 text-[11px] text-rose-300">
            No se pudo obtener el informe. Revisa la conexión con la API.
          </p>
        ) : null}

        {!loading && report ? (
          <div className="min-h-0 flex-1 space-y-3 overflow-y-auto pr-1">
            {metrics ? (
              <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
                {[
                  ['Loudness', `${metrics.lufs.toFixed(2)} LUFS`],
                  ['RMS', `${metrics.rmsDb.toFixed(2)} dB`],
                  ['Pico', `${metrics.peakDb.toFixed(2)} dB`],
                  ['Piso de ruido', `${metrics.noiseFloorDb.toFixed(1)} dB`],
                  ['Duración', `${metrics.duration.toFixed(1)} s`],
                  ['Muestra', `${metrics.sampleRate} Hz`],
                  ['Tono inicio', `${metrics.roomToneStart.toFixed(1)} s`],
                  ['Tono final', `${metrics.roomToneEnd.toFixed(1)} s`],
                ].map(([label, value]) => (
                  <div key={label} className="studio-card p-2">
                    <p className="text-[9px] uppercase tracking-widest text-slate-500">{label}</p>
                    <p className="mt-0.5 text-[12px] font-semibold text-slate-100">{value}</p>
                  </div>
                ))}
              </div>
            ) : null}

            <div className="space-y-1.5">
              {report.checks.map((check) => (
                <div
                  key={check.id}
                  className="flex items-center gap-2 rounded-lg border border-white/5 bg-white/[0.02] px-2.5 py-1.5"
                >
                  <span
                    className={`shrink-0 rounded-full border px-1.5 py-0.5 text-[9px] font-semibold uppercase ${
                      STATUS_STYLE[check.status] ?? STATUS_STYLE.warn
                    }`}
                  >
                    {STATUS_LABEL[check.status] ?? check.status}
                  </span>
                  <span className="text-[11px] text-slate-200">{check.label}</span>
                  <span className="ml-auto text-right font-mono text-[10px] text-slate-400">
                    {formatValue(check.value)} <span className="text-slate-600">/ {check.target}</span>
                  </span>
                </div>
              ))}
            </div>
          </div>
        ) : null}

        <div className="mt-3 flex items-center justify-between gap-2">
          <p className="text-[10px] text-slate-500">
            Revisa RMS -23 a -18 dB, pico ≤ -3 dB, ruido ≤ -60 dB y tono de sala de 1 a 5 s.
          </p>
          <div className="flex shrink-0 items-center gap-2">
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
