import { useCallback, useEffect, useState } from 'react'
import { BookOpen, Download, Eye, Loader2, Plus, Trash2, Upload, X } from 'lucide-react'
import { toast } from 'sonner'
import { studioApi } from '../api'
import type {
  PronunciationDictionary,
  PronunciationEntry,
  PronunciationKind,
  PronunciationPreview,
  PronunciationResponse,
  PronunciationScan,
} from '../types'

interface PronunciationModalProps {
  open: boolean
  projectId: string
  language: string
  onClose: () => void
  onUpdate: (dictionary: PronunciationDictionary) => void
}

const EMPTY: PronunciationDictionary = { rules: [], aliases: [], phonemes: [] }
const fieldClass =
  'rounded-md border border-white/10 bg-black/30 px-2 py-1 text-xs text-slate-200 outline-none focus:border-sky-400/60'
const labelClass = 'mb-1 block text-[9px] font-medium uppercase tracking-widest text-slate-500'

function SectionTitle({ title, count, hint }: { title: string; count: number; hint: string }) {
  return (
    <div className="mb-1.5 flex items-baseline gap-2">
      <span className="text-[11px] font-semibold text-slate-200">{title}</span>
      <span className="rounded bg-white/5 px-1.5 text-[9px] text-slate-400">{count}</span>
      <span className="text-[9px] text-slate-500">{hint}</span>
    </div>
  )
}

function EntryRow({
  entry,
  busy,
  onToggle,
  onDelete,
  children,
}: {
  entry: PronunciationEntry
  busy: boolean
  onToggle: () => void
  onDelete: () => void
  children: React.ReactNode
}) {
  const enabled = entry.enabled !== false
  return (
    <div className={`flex items-center gap-2 rounded-md border px-2 py-1.5 ${
      enabled ? 'border-white/10 bg-black/20' : 'border-white/5 bg-black/20 opacity-50'
    }`}>
      <input
        type="checkbox"
        checked={enabled}
        onChange={onToggle}
        disabled={busy}
        className="h-3 w-3 shrink-0 accent-sky-400"
        title="Activar o desactivar"
      />
      <div className="min-w-0 flex-1 truncate text-[11px] text-slate-300">{children}</div>
      <button
        type="button"
        disabled={busy}
        onClick={onDelete}
        className="shrink-0 rounded p-0.5 text-slate-500 hover:text-rose-300 disabled:opacity-40"
        title="Eliminar entrada"
      >
        <Trash2 className="h-3 w-3" />
      </button>
    </div>
  )
}

export function PronunciationModal({ open, projectId, language, onClose, onUpdate }: PronunciationModalProps) {
  const [dictionary, setDictionary] = useState<PronunciationDictionary>(EMPTY)
  const [loading, setLoading] = useState(false)
  const [busy, setBusy] = useState(false)
  const [previewText, setPreviewText] = useState('')
  const [preview, setPreview] = useState<PronunciationPreview | PronunciationScan | null>(null)
  const [importMerge, setImportMerge] = useState(false)
  const [ruleFind, setRuleFind] = useState('')
  const [ruleReplace, setRuleReplace] = useState('')
  const [ruleWholeWord, setRuleWholeWord] = useState(true)
  const [ruleMatchCase, setRuleMatchCase] = useState(false)
  const [aliasTerm, setAliasTerm] = useState('')
  const [aliasValue, setAliasValue] = useState('')
  const [phonemeWord, setPhonemeWord] = useState('')
  const [phonemeValue, setPhonemeValue] = useState('')

  const applyResponse = useCallback((response: PronunciationResponse) => {
    setDictionary(response.pronunciation)
    onUpdate(response.pronunciation)
  }, [onUpdate])

  const reload = useCallback(async () => {
    const response = await studioApi.pronunciation(projectId)
    setDictionary(response.pronunciation)
  }, [projectId])

  useEffect(() => {
    if (!open || !projectId) return
    let cancelled = false
    setLoading(true)
    setPreview(null)
    studioApi.pronunciation(projectId)
      .then((response) => {
        if (!cancelled) setDictionary(response.pronunciation)
      })
      .catch((error) => {
        if (!cancelled) toast.error(error instanceof Error ? error.message : 'No se pudo cargar el diccionario')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => { cancelled = true }
  }, [open, projectId])

  if (!open) return null

  const run = async (action: () => Promise<void>, errorText: string) => {
    if (busy) return
    setBusy(true)
    try {
      await action()
    } catch (error) {
      toast.error(error instanceof Error ? error.message : errorText)
    } finally {
      setBusy(false)
    }
  }

  const addRule = () => run(async () => {
    if (!ruleFind.trim()) {
      toast.error('Escribe el texto que quieres cambiar')
      return
    }
    const response = await studioApi.addPronunciationEntry(projectId, 'rules', {
      find: ruleFind,
      replace: ruleReplace,
      wholeWord: ruleWholeWord,
      matchCase: ruleMatchCase,
    })
    applyResponse(response)
    setRuleFind('')
    setRuleReplace('')
    toast.success('Regla añadida')
  }, 'No se pudo añadir la regla')

  const addAlias = () => run(async () => {
    if (!aliasTerm.trim() || !aliasValue.trim()) {
      toast.error('Escribe el término y su alias')
      return
    }
    const response = await studioApi.addPronunciationEntry(projectId, 'aliases', {
      term: aliasTerm,
      alias: aliasValue,
    })
    applyResponse(response)
    setAliasTerm('')
    setAliasValue('')
    toast.success('Alias añadido')
  }, 'No se pudo añadir el alias')

  const addPhoneme = () => run(async () => {
    if (!phonemeWord.trim() || !phonemeValue.trim()) {
      toast.error('Escribe la palabra y sus fonemas')
      return
    }
    const response = await studioApi.addPronunciationEntry(projectId, 'phonemes', {
      word: phonemeWord,
      phonemes: phonemeValue,
    })
    applyResponse(response)
    setPhonemeWord('')
    setPhonemeValue('')
    toast.success('Fonema añadido')
  }, 'No se pudo añadir el fonema')

  const toggleEntry = (kind: PronunciationKind, entry: PronunciationEntry) => run(async () => {
    const response = await studioApi.updatePronunciationEntry(projectId, kind, entry.id, {
      enabled: entry.enabled === false,
    })
    applyResponse(response)
  }, 'No se pudo cambiar la entrada')

  const deleteEntry = (kind: PronunciationKind, entry: PronunciationEntry) => run(async () => {
    await studioApi.deletePronunciationEntry(projectId, kind, entry.id)
    await reload()
    toast.success('Entrada eliminada')
  }, 'No se pudo eliminar la entrada')

  const runPreview = () => run(async () => {
    const result = await studioApi.previewPronunciation(
      projectId,
      previewText.trim() ? previewText : undefined,
      language,
    )
    setPreview(result)
  }, 'No se pudo probar el texto')

  const exportLexicon = (format: 'json' | 'pls') => run(async () => {
    const content = await studioApi.exportLexicon(projectId, format)
    const blob = new Blob([content], { type: format === 'json' ? 'application/json' : 'application/xml' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${projectId}-lexicon.${format}`
    link.click()
    URL.revokeObjectURL(url)
    toast.success(`Lexicón ${format.toUpperCase()} exportado`)
  }, 'No se pudo exportar el lexicón')

  const importLexicon = (file: File) => run(async () => {
    const response = await studioApi.importLexicon(projectId, file, importMerge)
    applyResponse(response)
    toast.success('Lexicón importado')
  }, 'No se pudo importar el lexicón')

  const summary = {
    rules: dictionary.rules.length,
    aliases: dictionary.aliases.length,
    phonemes: dictionary.phonemes.length,
  }

  return (
    <div
      className="studio-overlay fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="studio-glass-strong studio-modal flex max-h-[85vh] w-full max-w-3xl flex-col rounded-xl p-4 shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="mb-3 flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-sky-400" />
          <h2 className="text-sm font-semibold text-slate-100">Diccionario de pronunciación</h2>
          <span className="text-[10px] text-slate-500">Se aplica antes de generar el audio. El texto del guion no cambia.</span>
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
            <Loader2 className="h-4 w-4 animate-spin text-sky-400" /> Cargando diccionario…
          </div>
        ) : (
          <div className="min-h-0 flex-1 space-y-3 overflow-y-auto pr-1">
            <div className="rounded-lg border border-white/5 bg-white/[0.02] p-2">
              <SectionTitle title="Reglas" count={summary.rules} hint="Reemplazos de texto: números, siglas, abreviaturas." />
              {dictionary.rules.length === 0 ? (
                <p className="text-[10px] text-slate-500">Sin reglas.</p>
              ) : (
                <div className="space-y-1">
                  {dictionary.rules.map((entry) => (
                    <EntryRow
                      key={entry.id}
                      entry={entry}
                      busy={busy}
                      onToggle={() => void toggleEntry('rules', entry)}
                      onDelete={() => void deleteEntry('rules', entry)}
                    >
                      <span className="text-slate-200">{entry.find}</span>
                      <span className="mx-1 text-slate-500">→</span>
                      <span className="text-sky-300">{entry.replace || '(nada)'}</span>
                      <span className="ml-2 text-[9px] text-slate-500">
                        {entry.wholeWord === false ? 'subcadena' : 'toda palabra'}
                        {entry.matchCase ? ' · mayúsculas' : ''}
                      </span>
                    </EntryRow>
                  ))}
                </div>
              )}
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                <input
                  value={ruleFind}
                  onChange={(event) => setRuleFind(event.target.value)}
                  placeholder="Texto original"
                  className={`${fieldClass} w-40`}
                />
                <input
                  value={ruleReplace}
                  onChange={(event) => setRuleReplace(event.target.value)}
                  placeholder="Se lee como"
                  className={`${fieldClass} w-40`}
                />
                <label className="flex items-center gap-1 text-[10px] text-slate-400">
                  <input
                    type="checkbox"
                    checked={ruleWholeWord}
                    onChange={(event) => setRuleWholeWord(event.target.checked)}
                    className="h-3 w-3 accent-sky-400"
                  />
                  Toda palabra
                </label>
                <label className="flex items-center gap-1 text-[10px] text-slate-400">
                  <input
                    type="checkbox"
                    checked={ruleMatchCase}
                    onChange={(event) => setRuleMatchCase(event.target.checked)}
                    className="h-3 w-3 accent-sky-400"
                  />
                  Mayúsculas
                </label>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void addRule()}
                  className="flex items-center gap-1 rounded-md border border-sky-400/30 bg-sky-400/10 px-2 py-1 text-[10px] text-sky-300 hover:bg-sky-400/20 disabled:opacity-40"
                >
                  <Plus className="h-3 w-3" /> Añadir regla
                </button>
              </div>
            </div>

            <div className="rounded-lg border border-white/5 bg-white/[0.02] p-2">
              <SectionTitle title="Alias" count={summary.aliases} hint="Nombres propios y siglas: se leen con el alias, palabra completa." />
              {dictionary.aliases.length === 0 ? (
                <p className="text-[10px] text-slate-500">Sin alias.</p>
              ) : (
                <div className="space-y-1">
                  {dictionary.aliases.map((entry) => (
                    <EntryRow
                      key={entry.id}
                      entry={entry}
                      busy={busy}
                      onToggle={() => void toggleEntry('aliases', entry)}
                      onDelete={() => void deleteEntry('aliases', entry)}
                    >
                      <span className="text-slate-200">{entry.term}</span>
                      <span className="mx-1 text-slate-500">=</span>
                      <span className="text-sky-300">{entry.alias}</span>
                    </EntryRow>
                  ))}
                </div>
              )}
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                <input
                  value={aliasTerm}
                  onChange={(event) => setAliasTerm(event.target.value)}
                  placeholder="Término"
                  className={`${fieldClass} w-40`}
                />
                <input
                  value={aliasValue}
                  onChange={(event) => setAliasValue(event.target.value)}
                  placeholder="Se lee como"
                  className={`${fieldClass} w-40`}
                />
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void addAlias()}
                  className="flex items-center gap-1 rounded-md border border-sky-400/30 bg-sky-400/10 px-2 py-1 text-[10px] text-sky-300 hover:bg-sky-400/20 disabled:opacity-40"
                >
                  <Plus className="h-3 w-3" /> Añadir alias
                </button>
              </div>
            </div>

            <div className="rounded-lg border border-white/5 bg-white/[0.02] p-2">
              <SectionTitle title="Fonemas (IPA)" count={summary.phonemes} hint="Se guardan y se exportan en el lexicón; ZONOS3 no recibe IPA directamente." />
              {dictionary.phonemes.length === 0 ? (
                <p className="text-[10px] text-slate-500">Sin fonemas.</p>
              ) : (
                <div className="space-y-1">
                  {dictionary.phonemes.map((entry) => (
                    <EntryRow
                      key={entry.id}
                      entry={entry}
                      busy={busy}
                      onToggle={() => void toggleEntry('phonemes', entry)}
                      onDelete={() => void deleteEntry('phonemes', entry)}
                    >
                      <span className="text-slate-200">{entry.word}</span>
                      <span className="mx-1 text-slate-500">/</span>
                      <span className="text-sky-300">{entry.phonemes}</span>
                      <span className="text-slate-500">/</span>
                    </EntryRow>
                  ))}
                </div>
              )}
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                <input
                  value={phonemeWord}
                  onChange={(event) => setPhonemeWord(event.target.value)}
                  placeholder="Palabra"
                  className={`${fieldClass} w-40`}
                />
                <input
                  value={phonemeValue}
                  onChange={(event) => setPhonemeValue(event.target.value)}
                  placeholder="Fonemas IPA (ej. ˈaɪ.bʊk)"
                  className={`${fieldClass} w-48`}
                />
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void addPhoneme()}
                  className="flex items-center gap-1 rounded-md border border-sky-400/30 bg-sky-400/10 px-2 py-1 text-[10px] text-sky-300 hover:bg-sky-400/20 disabled:opacity-40"
                >
                  <Plus className="h-3 w-3" /> Añadir fonema
                </button>
              </div>
            </div>

            <div className="rounded-lg border border-white/5 bg-white/[0.02] p-2">
              <label className={labelClass}>Probar texto</label>
              <div className="flex items-start gap-2">
                <textarea
                  value={previewText}
                  onChange={(event) => setPreviewText(event.target.value)}
                  rows={2}
                  placeholder="Escribe un texto o deja vacío para ver qué clips cambian"
                  className={`${fieldClass} min-w-0 flex-1 resize-y leading-relaxed`}
                />
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void runPreview()}
                  className="flex shrink-0 items-center gap-1 rounded-md border border-white/10 px-2 py-1 text-[10px] text-slate-300 hover:bg-white/5 disabled:opacity-40"
                >
                  <Eye className="h-3 w-3" /> Probar
                </button>
              </div>
              {preview ? (
                <div className="mt-2 space-y-1 rounded-md border border-white/5 bg-black/20 p-2 text-[10px]">
                  {'matches' in preview ? (
                    <>
                      <p className="text-slate-400">Original: <span className="text-slate-300">{preview.original}</span></p>
                      <p className="text-slate-400">Habla: <span className="text-sky-300">{preview.spoken}</span></p>
                      {preview.matches.length === 0 ? (
                        <p className="text-slate-500">Sin cambios.</p>
                      ) : (
                        preview.matches.map((match) => (
                          <p key={`${match.kind}-${match.id}`} className="text-slate-500">
                            {match.term} → {match.replacement} ({match.count}x)
                          </p>
                        ))
                      )}
                    </>
                  ) : (
                    <p className="text-slate-400">
                      Clips que cambian: <span className="text-sky-300">{preview.changed ?? 0}</span>
                    </p>
                  )}
                </div>
              ) : null}
            </div>
          </div>
        )}

        <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-white/10 pt-3">
          <label className="flex items-center gap-1 text-[10px] text-slate-400">
            <input
              type="checkbox"
              checked={importMerge}
              onChange={(event) => setImportMerge(event.target.checked)}
              className="h-3 w-3 accent-sky-400"
            />
            Combinar al importar
          </label>
          <label className="flex cursor-pointer items-center gap-1 rounded-md border border-white/10 px-2 py-1 text-[10px] text-slate-300 hover:bg-white/5">
            <Upload className="h-3 w-3" /> Importar lexicón
            <input
              type="file"
              accept=".json,.pls,.xml,application/json,application/xml,text/xml"
              className="hidden"
              onChange={(event) => {
                const file = event.target.files?.[0]
                if (file) void importLexicon(file)
                event.currentTarget.value = ''
              }}
            />
          </label>
          <button
            type="button"
            disabled={busy}
            onClick={() => void exportLexicon('json')}
            className="flex items-center gap-1 rounded-md border border-white/10 px-2 py-1 text-[10px] text-slate-300 hover:bg-white/5 disabled:opacity-40"
          >
            <Download className="h-3 w-3" /> Exportar JSON
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => void exportLexicon('pls')}
            className="flex items-center gap-1 rounded-md border border-white/10 px-2 py-1 text-[10px] text-slate-300 hover:bg-white/5 disabled:opacity-40"
          >
            <Download className="h-3 w-3" /> Exportar PLS
          </button>
          <button
            type="button"
            onClick={onClose}
            className="ml-auto rounded-md bg-sky-500 px-3 py-1.5 text-[11px] font-semibold text-slate-950 hover:bg-sky-400"
          >
            Cerrar
          </button>
        </div>
      </div>
    </div>
  )
}
