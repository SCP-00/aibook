import { useEffect, useMemo, useState } from 'react'
import { ArrowDown, Check, CirclePlay, Plus, Search, Sparkles } from 'lucide-react'
import { toast } from 'sonner'
import { studioApi, audioUrl, type Direction } from '../api'
import type { StudioProject, StudioCharacter, StudioClip, ClipTake, StudioVoice, StudioMeta } from '../types'

type Common = {
  book: StudioProject
  commit: (project: StudioProject) => void
  flush: () => Promise<boolean>
  refresh: () => Promise<void>
}
const spoken = (c: StudioClip) => ['dialogue', 'thought', 'narration'].includes(c.type)
const time = (sec: number) => Math.floor(sec / 60) + ':' + String(Math.floor(sec % 60)).padStart(2, '0')
const problem = (e: unknown) => toast.error(e instanceof Error ? e.message : 'No se pudo completar')

export function ScriptView({
  book,
  commit,
  flush,
  selected,
  select,
  update,
  generate,
  add,
  takes,
  activate,
  meta,
  position,
  playing,
  inspect,
}: Common & {
  selected: string | null
  select: (c: StudioClip) => void
  update: (id: string, fields: Partial<StudioClip>) => void
  generate: (ids: string[]) => void
  add: () => void
  takes: ClipTake[]
  activate: (id: string, take: string) => void
  meta: StudioMeta | null
  position: number
  playing: boolean
  inspect: () => void
}) {
  const [chapter, setChapter] = useState('')
  const [who, setWho] = useState('')
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('')
  const [checked, check] = useState<string[]>([])
  const [hint, suggest] = useState<(Direction & { clip: string; text: string }) | null>(null)
  const [waiting, wait] = useState(false)
  const [compare, showCompare] = useState(false)
  const lines = useMemo(() => book.clips.filter(spoken).sort((a, b) => a.start - b.start), [book.clips])
  const chapters = book.chapters ?? []
  const index = chapters.findIndex((c) => c.id === chapter)
  const list = lines.filter(
    (c) =>
      (index < 0 ||
        (c.start >= chapters[index].start && c.start < (chapters[index + 1]?.start ?? Infinity))) &&
      (!who || c.characterId === who) &&
      (!filter ||
        (filter === 'review'
          ? !c.approved
          : filter === 'pending'
            ? c.status !== 'ready'
            : c.status === filter)) &&
      c.text.toLowerCase().includes(query.toLowerCase()),
  )
  const targets = list.filter(
    (c) => c.text.trim() && !c.locked && (checked.length ? checked.includes(c.id) : c.status !== 'ready'),
  )
  const seconds = targets.reduce((n, c) => n + Math.max(1, c.text.trim().split(/\s+/).length / 2.6) * 1.5, 0)
  const approved = lines.filter((c) => c.approved).length
  const jump = (c: StudioClip) => {
    select(c)
    requestAnimationFrame(() => document.getElementById('line-' + c.id)?.scrollIntoView({ block: 'center' }))
  }
  useEffect(() => {
    document.getElementById('line-' + selected)?.scrollIntoView({ block: 'nearest' })
  }, [selected])
  const advice = async (c: StudioClip) => {
    if (!(await flush())) return
    wait(true)
    try {
      suggest({ ...(await studioApi.direction(book.id, c.id)), clip: c.id, text: c.text })
    } catch (e) {
      problem(e)
    } finally {
      wait(false)
    }
  }
  const apply = (c: StudioClip, h: Direction) => {
    const next = lines[lines.indexOf(c) + 1]
    commit({
      ...book,
      clips: book.clips.map((x) =>
        x.id === c.id
          ? {
              ...x,
              attitude: h.id,
              speed: h.speed,
              volume: h.volume,
              pauseAfter: h.pause,
              approved: false,
              status: x.audio ? 'stale' : 'idle',
            }
          : x === next && !x.locked
            ? { ...x, start: c.start + c.duration + h.pause }
            : x,
      ),
    })
    suggest(null)
  }
  const arrange = () => {
    if (
      !window.confirm(
        '¿Ordenar la narración con las duraciones actuales? Se conservarán los marcadores junto a sus frases. Las pistas de fondo y las líneas bloqueadas no se moverán.',
      )
    )
      return
    const moved = new Map<string, number>()
    let end = 0
    for (const [i, line] of lines.entries()) {
      const start = i === 0 || line.locked ? line.start : end
      if (line.locked && start < end) {
        toast.error('Una frase bloqueada impide ajustar los tiempos')
        return
      }
      moved.set(line.id, start)
      end = start + line.duration + (line.pauseAfter ?? 0.35)
    }
    const chapters = book.chapters?.map((ch) => {
      const first = lines.find((l) => l.start >= ch.start)
      return !first || ch.start === 0
        ? ch
        : { ...ch, start: Math.max(0, moved.get(first.id)! - (first.start - ch.start)) }
    })
    commit({
      ...book,
      chapters,
      clips: book.clips.map((c) => (moved.has(c.id) ? { ...c, start: moved.get(c.id)! } : c)),
    })
    toast.success('Tiempos ajustados. Puedes deshacer este cambio.')
  }
  const reset = () => {
    setChapter('')
    setFilter('')
    setQuery('')
    setWho('')
    check([])
  }
  return (
    <div
      className="ab ab-script"
      onPlayCapture={(event) => {
        const current = event.target
        for (const audio of document.querySelectorAll<HTMLAudioElement>('.ab audio')) {
          if (audio !== current) audio.pause()
        }
      }}
    >
      <aside>
        <small>PROGRESO DEL LIBRO</small>
        <h3>
          {approved} de {lines.length} aprobadas
        </h3>
        <progress max={lines.length || 1} value={approved} />
        <button className={!chapter ? 'chosen' : ''} onClick={reset}>
          Todo el guion · {lines.length}
        </button>
        {chapters.map((ch) => (
          <button
            key={ch.id}
            className={chapter === ch.id ? 'chosen' : ''}
            onClick={() => {
              setChapter(ch.id)
              check([])
            }}
          >
            {ch.title}
          </button>
        ))}
        <label>
          Personaje
          <select
            aria-label="Filtrar por personaje"
            value={who}
            onChange={(e) => {
              setWho(e.target.value)
              check([])
            }}
          >
            <option value="">Todos</option>
            {book.characters.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Estado
          <select
            aria-label="Filtrar por estado"
            value={filter}
            onChange={(e) => {
              setFilter(e.target.value)
              check([])
            }}
          >
            <option value="">Todos</option>
            <option value="review">Por revisar</option>
            <option value="pending">Por generar</option>
            <option value="error">Errores</option>
            <option value="stale">Audio anterior</option>
          </select>
        </label>
        <button
          onClick={() => {
            reset()
            add()
          }}
        >
          <Plus />
          Añadir línea
        </button>
        <button disabled={lines.length < 2} onClick={arrange}>
          Ajustar tiempos
        </button>
      </aside>
      <section>
        <div className="ab-row ab-tools">
          <label className="ab-search">
            <Search />
            <input
              type="search"
              value={query}
              aria-label="Buscar en el guion"
              placeholder="Buscar en el guion"
              onChange={(e) => {
                setQuery(e.target.value)
                check([])
              }}
            />
          </label>
          <button
            onClick={() => {
              const i = list.findIndex((c) => c.id === selected)
              const next = [...list.slice(i + 1), ...list.slice(0, i + 1)].find((c) => !c.approved)
              if (next) jump(next)
              else toast.info('Todo revisado')
            }}
          >
            <ArrowDown />
            Por revisar
          </button>
          {checked.length > 0 && <button onClick={() => check([])}>Desmarcar</button>}
          <button
            className="action"
            disabled={!targets.length}
            onClick={() => generate(targets.map((c) => c.id))}
          >
            {checked.length ? 'Generar selección' : 'Generar pendientes'} · {targets.length}
            {seconds > 0 ? ' ≈ ' + time(seconds) : ''}
          </button>
        </div>
        {!list.length && (
          <div className="ab-card">
            <h2>{lines.length ? 'Sin coincidencias' : 'Empieza tu guion'}</h2>
            <button onClick={lines.length ? reset : add}>
              {lines.length ? 'Quitar filtros' : '+ Añadir primera línea'}
            </button>
          </div>
        )}
        {list.map((c) => {
          const active = c.id === selected
          const character = book.characters.find((x) => x.id === c.characterId)
          const status = c.locked
            ? 'Bloqueada'
            : c.approved
              ? 'Aprobada'
              : {
                  ready: 'Por revisar',
                  idle: 'Sin audio',
                  stale: 'Audio anterior',
                  error: 'Error',
                  generating: 'Generando',
                }[c.status]
          return (
            <article
              id={'line-' + c.id}
              key={c.id}
              className={
                (active ? 'selected ' : '') +
                (playing && position >= c.start && position < c.start + c.duration ? 'sounding' : '')
              }
            >
              <div className="ab-row">
                <input
                  type="checkbox"
                  aria-label={'Seleccionar ' + c.text.slice(0, 40)}
                  disabled={c.locked}
                  checked={checked.includes(c.id)}
                  onChange={(e) =>
                    check(e.target.checked ? [...checked, c.id] : checked.filter((id) => id !== c.id))
                  }
                />
                <b style={{ color: character?.color }}>{character?.name ?? 'Narración'}</b>
                <small>
                  {time(c.start)} · {c.duration.toFixed(1)} s
                </small>
                <span className={'ab-state ' + c.status}>{status}</span>
                <button
                  className="end"
                  disabled={!c.audio}
                  onClick={() => {
                    select(c)
                    const a = document.getElementById('ab-preview') as HTMLAudioElement
                    a.src = audioUrl(c.audio!)
                    a.currentTime = c.trimStart
                    a.ontimeupdate = () => {
                      if (a.currentTime >= c.trimStart + c.duration) a.pause()
                    }
                    void a.play().catch(problem)
                  }}
                >
                  <CirclePlay />
                  Escuchar
                </button>
              </div>
              {active ? (
                <textarea
                  aria-label="Texto de la línea"
                  readOnly={c.locked}
                  value={c.text}
                  rows={Math.min(9, Math.max(2, Math.ceil(c.text.length / 68)))}
                  onChange={(e) => update(c.id, { text: e.target.value })}
                />
              ) : (
                <button className="prose-line" onClick={() => select(c)}>
                  {c.text || 'Escribe una línea…'}
                </button>
              )}
              {active && (
                <>
                  <div className="ab-row">
                    <select
                      aria-label="Personaje de la línea"
                      disabled={c.locked}
                      value={c.characterId ?? ''}
                      onChange={(e) => update(c.id, { characterId: e.target.value })}
                    >
                      <option value="" disabled>
                        Personaje
                      </option>
                      {book.characters.map((x) => (
                        <option key={x.id} value={x.id}>
                          {x.name}
                        </option>
                      ))}
                    </select>
                    <select
                      aria-label="Intención"
                      disabled={c.locked}
                      value={c.attitude}
                      onChange={(e) => {
                        const h = meta?.attitudes.find((x) => x.id === e.target.value)
                        if (h) update(c.id, { attitude: h.id, speed: h.speed, volume: h.volume })
                      }}
                    >
                      {meta?.attitudes.map((h) => (
                        <option key={h.id} value={h.id}>
                          {h.label}
                        </option>
                      ))}
                    </select>
                    <button disabled={waiting || c.locked} onClick={() => void advice(c)}>
                      <Sparkles />
                      {waiting ? 'Analizando…' : 'Sugerir'}
                    </button>
                    <button disabled={c.locked || !c.text.trim()} onClick={() => generate([c.id])}>
                      {c.audio ? 'Regenerar' : 'Generar'}
                    </button>
                    <button
                      disabled={!c.audio || c.status !== 'ready'}
                      onClick={() => update(c.id, { approved: !c.approved })}
                    >
                      <Check />
                      {c.approved ? 'Reabrir' : 'Aprobar'}
                    </button>
                    <button onClick={() => showCompare(!compare)}>Tomas A/B · {takes.length}</button>
                    <button onClick={inspect}>Ajustes</button>
                  </div>
                  {c.error && <p role="alert">{c.error}</p>}
                  {hint?.clip === c.id && hint.text === c.text && (
                    <div className="ab-row">
                      {hint.source} · {hint.label} · {hint.speed}× · volumen {Math.round(hint.volume * 100)}%
                      · pausa antes de la siguiente línea libre {hint.pause}s
                      <button disabled={c.locked} onClick={() => apply(c, hint)}>
                        Aplicar
                      </button>
                    </div>
                  )}
                  {compare && (
                    <div className="ab-row">
                      {!takes.length
                        ? 'Guarda una toma en Ajustes o regenera esta frase.'
                        : takes.map((t, i) => (
                            <label key={t.id}>
                              Toma {i + 1} · {meta?.attitudes.find(a=>a.id===t.attitude)?.label??t.label} {c.audio===t.audio?'· Activa':''}
                              {t.levelReport && <small>{t.levelReport.inputLUFS} → {t.levelReport.outputLUFS} LUFS · pico {t.levelReport.peakDb} dBFS</small>}
                              {t.unverified?' · Original sin verificar':''}
                              <button onClick={e=>{const audio=e.currentTarget.parentElement?.querySelector('audio');if(audio)void audio.play().catch(problem)}}>Escuchar toma {i+1}</button>
                              <audio preload="none" controls src={audioUrl(t.audio)} />
                              <button disabled={c.locked} onClick={() => activate(c.id, t.id)}>
                                Usar toma {i + 1}
                              </button>
                            </label>
                          ))}
                    </div>
                  )}
                </>
              )}
            </article>
          )
        })}
      </section>
    </div>
  )
}

export function CastView({
  book,
  commit,
  flush,
  refresh,
  voices,
  add,
  change,
  inspect,
}: Common & {
  voices: StudioVoice[]
  add: () => void
  change: (id: string, fields: Partial<StudioCharacter>) => void
  inspect: (id: string) => void
}) {
  const [library, store] = useState<StudioCharacter[]>(() => {
    try {
      const saved = JSON.parse(localStorage.getItem('aibook.cast') || '[]')
      return Array.isArray(saved) ? saved : []
    } catch {
      return []
    }
  })
  const [sample, setSample] = useState('Aquella noche todo parecía posible.')
  const [busy, setBusy] = useState(false)
  const apply = (c: StudioCharacter, all = false) => {
    if (
      !window.confirm(
        all
          ? '¿Asignar este narrador a todas las líneas desbloqueadas?'
          : '¿Aplicar la voz y el idioma a sus líneas desbloqueadas?',
      )
    )
      return
    commit({
      ...book,
      clips: book.clips.map((x) =>
        spoken(x) && !x.locked && (all || x.characterId === c.id)
          ? {
              ...x,
              characterId: c.id,
              voice: c.voice,
              language: c.language,
              speed: c.speed,
              status: x.audio ? 'stale' : 'idle',
              approved: false,
            }
          : x,
      ),
    })
    toast.success('Reparto actualizado')
  }
  const reference = async (c: StudioCharacter, file?: File) => {
    if (!file || !(await flush())) return
    const text = window.prompt('Transcripción opcional del WAV autorizado (mínimo 1 segundo)', '')
    if (text === null) return
    try {
      await studioApi.reference(book.id, c.id, file, text)
      await refresh()
      toast.success('Referencia vinculada')
    } catch (e) {
      problem(e)
    }
  }
  const preview = async (c: StudioCharacter) => {
    if (!(await flush())) return
    setBusy(true)
    try {
      const url = await studioApi.audition(book.id, c.id, sample)
      const audio = document.getElementById('ab-preview') as HTMLAudioElement
      audio.ontimeupdate = null
      audio.src = url
      await audio.play()
    } catch (e) {
      problem(e)
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="ab ab-page">
      <h1>Personajes</h1>
      <div className="ab-row">
        <button className="action" onClick={add}>
          + Crear personaje
        </button>
        <select
          aria-label="Reutilizar voz"
          value=""
          onChange={(e) => {
            const c = library[Number(e.target.value)]
            if (c)
              commit({
                ...book,
                characters: [...book.characters, { ...c, id: 'char_' + crypto.randomUUID().slice(0, 8) }],
              })
          }}
        >
          <option value="" disabled>
            Reutilizar voz ({library.length})
          </option>
          {library.map((c, i) => (
            <option key={i} value={i}>
              {c.name} · {c.voice}
            </option>
          ))}
        </select>
        <input
          className="grow"
          aria-label="Frase de prueba"
          maxLength={300}
          value={sample}
          onChange={(e) => setSample(e.target.value)}
        />
      </div>
      <div className="ab-grid">
        {book.characters.map((c) => (
          <div key={c.id} className="ab-card">
            <small style={{ color: c.color }}>
              {book.clips.filter((x) => x.characterId === c.id).length} líneas ·{' '}
              {c.referenceAudio ? 'Clon WAV' : 'Voz del banco'}
            </small>
            <label>
              Nombre
              <input value={c.name} onChange={(e) => change(c.id, { name: e.target.value })} />
            </label>
            <label>
              Voz
              <select
                disabled={!!c.referenceAudio}
                value={c.voice}
                onChange={(e) => change(c.id, { voice: e.target.value })}
              >
                {[...new Set([c.voice, ...voices.map((v) => v.voice)])].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </label>
            <label>
              Idioma
              <input value={c.language} onChange={(e) => change(c.id, { language: e.target.value })} />
            </label>
            <div className="ab-row">
              <button disabled={busy || !sample.trim()} onClick={() => void preview(c)}>
                Probar voz
              </button>
              <button onClick={() => apply(c)}>Aplicar a sus líneas</button>
              <button onClick={() => apply(c, true)}>Narrador único</button>
              <button
                onClick={() => {
                  const list = [
                    { ...c, id: book.id + '-' + c.id },
                    ...library.filter((x) => x.id !== book.id + '-' + c.id),
                  ]
                  localStorage.setItem('aibook.cast', JSON.stringify(list))
                  store(list)
                  toast.success('Voz guardada en este navegador')
                }}
              >
                Guardar voz
              </button>
              <button onClick={() => inspect(c.id)}>Ajustes</button>
            </div>
            <label>
              Guía de voz para las sugerencias de dirección
              <textarea value={c.notes ?? ''} placeholder="Habla con calma y deja pausas cortas"
                onChange={(e) => change(c.id, { notes: e.target.value })} />
            </label>
            <label>
              {c.referenceAudio ? 'Referencia vinculada · Reemplazar WAV' : 'Clonar con un WAV autorizado'}
              <input type="file" accept=".wav" onChange={(e) => void reference(c, e.target.files?.[0])} />
            </label>
            {c.referenceAudio && (
              <button onClick={() => change(c.id, { referenceAudio: undefined, referenceText: undefined })}>
                Volver al banco
              </button>
            )}
          </div>
        ))}
      </div>
    </section>
  )
}
