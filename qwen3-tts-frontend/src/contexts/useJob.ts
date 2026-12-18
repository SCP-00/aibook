import { createContext, useContext } from 'react'
import type { Job, JobStatus } from '@/types/job'

interface JobContextType {
  currentJob: Job | null
  status: JobStatus | null
  error: string | null
  elapsedTime: number
  startJob: (jobId: number) => void
  stopJob: () => void
  resetJob: () => void
  loadCompletedJob: (job: Job) => void
}

export const JobContext = createContext<JobContextType | undefined>(undefined)

export function useJob() {
  const context = useContext(JobContext)
  if (!context) {
    throw new Error('useJob must be used within JobProvider')
  }
  return context
}
