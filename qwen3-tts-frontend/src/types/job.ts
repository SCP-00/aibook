export type JobStatus = 'pending' | 'processing' | 'completed' | 'failed'

export type JobType = 'custom_voice' | 'voice_design' | 'voice_clone'

export interface Job {
  id: number
  type: JobType
  status: JobStatus
  created_at: string
  updated_at: string
  error_message?: string
  audio_url?: string
  download_url?: string
  parameters: Record<string, unknown> & {
    use_cache?: boolean; x_vector_only_mode?: boolean
    speaker?: string; text?: string; language?: string; instruct?: string; ref_text?: string
    temperature?: number; max_new_tokens?: number; top_k?: number; top_p?: number; repetition_penalty?: number
  }
}

export interface JobCreateResponse {
  job_id: number
  status: string
  message: string
}

export interface JobListResponse {
  jobs: Job[]
  total: number
}

export interface JobState {
  currentJob: Job | null
  status: JobStatus | null
  error: string | null
  elapsedTime: number
}
