import { createContext, useContext } from 'react'
import type { Job } from '@/types/job'

interface HistoryContextType {
  jobs: Job[]
  total: number
  loading: boolean
  loadingMore: boolean
  hasMore: boolean
  error: string | null
  loadMore: () => Promise<void>
  refresh: () => Promise<void>
  retry: () => Promise<void>
  deleteJob: (id: number) => Promise<void>
}

export const HistoryContext = createContext<HistoryContextType | undefined>(undefined)

export function useHistoryContext() {
  const context = useContext(HistoryContext)
  if (!context) {
    throw new Error('useHistoryContext must be used within HistoryProvider')
  }
  return context
}
