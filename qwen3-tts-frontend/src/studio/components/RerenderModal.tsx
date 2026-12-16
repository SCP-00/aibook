import { Loader2, RefreshCw, ShieldAlert, Sparkles, X } from 'lucide-react'
import type { RerenderPlan, RerenderResult } from '../types'

interface RerenderModalProps {
  open: boolean
  loading: boolean
  plan: RerenderPlan | null
  result: RerenderResult | null
  includePending: boolean
  onTogglePending: (value: boolean) => void
  onPreview: () => void
  onRun: () => void
  onClose: () => void
}

export function RerenderModal({
  open,
  loading,
  plan,
  result,
  includePending,
  onTogglePending,
  onPreview,
  onRun,
  onClose,
}: RerenderModalProps) {
  if (!open) return null
  const summary = plan?.summary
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
          <RefreshCw className="h-4 w-4 text-sky-400" />
          <h2 className="text-sm font-semibold text-slate-100">Regenerar líneas cambiadas</h2>
          {!loading && summary ? (
            <span className="ml-1 rounded-full border border-sky-400/30 bg-sky-400/10 px-2 py-0.5 text-[10px] font-medium text-sky-300">
              {summary.toGenerate} a regenerar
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
            {result ? 'Regenerando líneas…' : 'Calculando el plan…'}
          </div>
        ) : null}

        {!loading && !plan ? (
          <p className="rounded-lg border border-rose-400/20 bg-rose-400/10 p-3 text-[11px] text-rose-300">
            No se pudo obtener el plan. Revisa la conexión con la API.
          </p>
        ) : null}

        {!loading && plan && summary ? (
          <div className="min-h-0 flex-1 space-y-3 overflow-y-auto pr-1">
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {[
                ['Cambiadas', `${summary.changed}`],
                ['Sin audio', `${summary.pending}`],
                ['Bloqueadas', `${summary.locked}`],
                ['Sin cambios', `${summary.unchanged}`],
              ].map(([label, value]) => (
                <div key={label} className="studio-card p-2">
                  <p className="text-[9px] uppercase tracking-widest text-slate-500">{label}</p>
                  <p className="mt-0.5 text-[12px] font-semibold text-slate-100">{value}</p>
                </div>
              ))}
            </div>

            <div className="rounded-lg border border-white/5 bg-white/[0.02] p-2 text-[10px] text-slate-400">
              <p className="mb-1 font-semibold uppercase tracking-widest text-slate-500">Costo estimado</p>
              <p>
                {summary.toGenerate} clips · {summary.characters} caracteres · {summary.words} palabras ·{' '}
                {summary.audioSeconds.toFixed(1)} s de audio · ~{summary.estimatedGenerationSeconds.toFixed(1)} s de generación
              </p>
            </div>

            <label className="flex cursor-pointer items-center gap-2 text-[11px] text-slate-300">
              <input
                type="checkbox"
                checked={includePending}
                onChange={(event) => onTogglePending(event.target.checked)}
                className="h-3.5 w-3.5 accent-sky-400"
              />
              Incluir también las líneas sin audio
            </label>

            {plan.targets.length === 0 ? (
              <p className="rounded-lg border border-emerald-400/20 bg-emerald-400/10 p-3 text-[11px] text-emerald-300">
                No hay líneas cambiadas para regenerar.
              </p>
            ) : (
              <div className="space-y-1.5">
                {plan.targets.map((target) => (
                  <div key={target.clipId} className="rounded-lg border border-white/5 bg-white/[0.02] px-2.5 py-2">
                    <div className="flex items-center gap-2">
                      <span className="shrink-0 rounded-full border border-sky-400/30 bg-sky-400/10 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-sky-300">
                        {target.kind === 'pending' ? 'Sin audio' : 'Cambiada'}
                      </span>
                      <span className="truncate text-[11px] text-slate-300">{target.text || 'Sin texto'}</span>
                      <span className="ml-auto shrink-0 font-mono text-[10px] text-slate-500">
                        ~{target.duration.toFixed(1)} s
                      </span>
                    </div>
                    <p className="mt-1 text-[10px] text-slate-500">{target.reason}</p>
                  </div>
                ))}
              </div>
            )}

            {plan.skipped.some((item) => item.locked) ? (
              <div className="rounded-lg border border-amber-400/20 bg-amber-400/5 p-2">
                <p className="mb-1 flex items-center gap-1 text-[10px] font-semibold uppercase tracking-widest text-amber-300">
                  <ShieldAlert className="h-3 w-3" /> Clips bloqueados
                </p>
                {plan.skipped.filter((item) => item.locked).map((item) => (
                  <p key={item.clipId} className="truncate text-[10px] text-slate-400">
                    {item.reason}: {item.text || item.clipId}
                  </p>
                ))}
              </div>
            ) : null}

            {result ? (
              <div className="rounded-lg border border-sky-400/20 bg-sky-400/5 p-2 text-[10px] text-slate-300">
                <p className="font-semibold text-sky-300">
                  Regeneradas: {result.generated ?? 0} · Errores: {result.errors?.length ?? 0}
                </p>
                {(result.errors ?? []).map((error) => (
                  <p key={error.clipId} className="truncate text-rose-300">
                    {error.clipId}: {error.error}
                  </p>
                ))}
              </div>
            ) : null}
          </div>
        ) : null}

        <div className="mt-3 flex items-center justify-between gap-2">
          <p className="text-[10px] text-slate-500">
            Solo se regeneran las líneas cuyo texto o voz cambió. Los clips bloqueados no se tocan.
          </p>
          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={onPreview}
              disabled={loading}
              className="flex items-center gap-1.5 rounded-md border border-white/10 px-3 py-1.5 text-[11px] text-slate-300 hover:bg-white/5 disabled:opacity-40"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Vista previa
            </button>
            <button
              type="button"
              onClick={onRun}
              disabled={loading || !plan || plan.targets.length === 0}
              className="flex items-center gap-1.5 rounded-md bg-sky-500 px-3 py-1.5 text-[11px] font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-40"
            >
              <Sparkles className="h-3.5 w-3.5" /> Regenerar ({plan?.targets.length ?? 0})
            </button>
            <button
              type="button"
              onClick={onClose}
              className="rounded-md border border-white/10 px-3 py-1.5 text-[11px] text-slate-300 hover:bg-white/5"
            >
              Cerrar
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
