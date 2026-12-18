import { useCallback, useEffect, useRef, useState, type SetStateAction } from 'react'
import { studioApi } from './api'
import type { StudioProject } from './types'

type Book = StudioProject | null

// Local edits share one serialized writer. Changes received from the server
// are already durable and must not trigger another PUT (especially on undo).
export function useBook() {
  const [project, show] = useState<Book>(null)
  const [saving, setSaving] = useState(false)
  const [failure, setFailure] = useState('')
  const live = useRef<Book>(null)
  const dirty = useRef(false)
  const timer = useRef<number | undefined>(undefined)
  const writing = useRef<Promise<boolean> | null>(null)

  const flush = useCallback((): Promise<boolean> => {
    clearTimeout(timer.current)
    if (writing.current) return writing.current
    if (!dirty.current) return Promise.resolve(true)
    const persist = async () => {
      setSaving(true)
      try {
        while (dirty.current && live.current) {
          const snapshot = live.current
          await studioApi.updateProject(snapshot)
          dirty.current = live.current !== snapshot
        }
        setFailure('')
        return true
      } catch (e) {
        setFailure(e instanceof Error ? e.message : 'Error de guardado')
        return false
      } finally {
        writing.current = null
        setSaving(false)
      }
    }
    writing.current = persist()
    return writing.current
  }, [])

  const setProject = useCallback((next: SetStateAction<Book>) => {
    live.current = typeof next === 'function' ? next(live.current) : next
    show(live.current)
  }, [])
  const edit = useCallback(
    (next: SetStateAction<Book>) => {
      setProject(next)
      dirty.current = true
      setSaving(true)
      clearTimeout(timer.current)
      timer.current = window.setTimeout(flush, 550)
    },
    [flush, setProject],
  )

  useEffect(() => {
    const guard = (e: BeforeUnloadEvent) => {
      if (dirty.current) {
        e.preventDefault()
        e.returnValue = true
      }
    }
    window.addEventListener('beforeunload', guard)
    return () => {
      window.removeEventListener('beforeunload', guard)
      void flush()
    }
  }, [flush])
  return { project, setProject, edit, saving, failure, flush }
}
