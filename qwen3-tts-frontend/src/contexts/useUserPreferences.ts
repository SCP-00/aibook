import { createContext, useContext } from 'react'
import type { UserPreferences } from '@/types/auth'

interface UserPreferencesContextType {
  preferences: UserPreferences | null
  isLoading: boolean
  updatePreferences: (prefs: Partial<UserPreferences>) => Promise<void>
  hasAliyunKey: boolean
  refetchPreferences: () => Promise<void>
  isBackendAvailable: (backend: string) => boolean
  changeLanguage: (lang: 'zh-CN' | 'zh-TW' | 'en-US' | 'ja-JP' | 'ko-KR') => Promise<void>
}

export const UserPreferencesContext = createContext<UserPreferencesContextType | undefined>(undefined)

export function useUserPreferences() {
  const context = useContext(UserPreferencesContext)
  if (!context) {
    throw new Error('useUserPreferences must be used within UserPreferencesProvider')
  }
  return context
}
