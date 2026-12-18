import { createContext, useContext } from 'react'
import type { Language, Speaker } from '@/types/tts'

interface AppContextType {
  currentTab: string
  setCurrentTab: (tab: string) => void
  languages: Language[]
  speakers: Speaker[]
  isLoadingConfig: boolean
}

export const AppContext = createContext<AppContextType | undefined>(undefined)

export function useApp() {
  const context = useContext(AppContext)
  if (!context) {
    throw new Error('useApp must be used within AppProvider')
  }
  return context
}
