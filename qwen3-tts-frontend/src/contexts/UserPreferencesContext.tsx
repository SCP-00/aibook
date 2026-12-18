import { UserPreferencesContext } from './useUserPreferences'
import { useCallback, useState, useEffect, type ReactNode } from 'react'
import { authApi } from '@/lib/api'
import { useAuth } from '@/contexts/useAuth'
import type { UserPreferences } from '@/types/auth'
import i18n from '@/locales'
import { loadFontsForLanguage, detectBrowserLanguage } from '@/lib/fontManager'

export function UserPreferencesProvider({ children }: { children: ReactNode }) {
  const { user, isAuthenticated } = useAuth()
  const [preferences, setPreferences] = useState<UserPreferences | null>(null)
  const [hasAliyunKey, setHasAliyunKey] = useState(false)
  const [isLoading, setIsLoading] = useState(true)

  const fetchPreferences = useCallback(async () => {
    if (!isAuthenticated || !user) {
      const browserLang = detectBrowserLanguage()
      loadFontsForLanguage(browserLang)
      setPreferences(null)
      setIsLoading(false)
      return
    }

    try {
      setIsLoading(true)
      const [prefs, keyVerification] = await Promise.all([
        authApi.getPreferences(),
        authApi.verifyAliyunKey().catch(() => ({ valid: false, message: '' })),
      ])

      setPreferences(prefs)
      setHasAliyunKey(keyVerification.valid)

      const lang = prefs.language || detectBrowserLanguage()
      loadFontsForLanguage(lang)
      await i18n.changeLanguage(lang)

      const cacheKey = `user_preferences_${user.id}`
      localStorage.setItem(cacheKey, JSON.stringify(prefs))
    } catch {
      const cacheKey = `user_preferences_${user.id}`
      const cached = localStorage.getItem(cacheKey)
      if (cached) {
        const cachedPrefs = JSON.parse(cached)
        setPreferences(cachedPrefs)
        if (cachedPrefs.language) {
          loadFontsForLanguage(cachedPrefs.language)
        }
      } else {
        const browserLang = detectBrowserLanguage()
        loadFontsForLanguage(browserLang)
        setPreferences({ default_backend: 'aliyun', onboarding_completed: false })
      }
    } finally {
      setIsLoading(false)
    }
  }, [isAuthenticated, user])

  useEffect(() => {
    fetchPreferences()
  }, [fetchPreferences])

  const updatePreferences = async (partialPrefs: Partial<UserPreferences>) => {
    if (!preferences || !user) return

    const newPrefs = { ...preferences, ...partialPrefs }

    const cacheKey = `user_preferences_${user.id}`
    localStorage.setItem(cacheKey, JSON.stringify(newPrefs))
    setPreferences(newPrefs)

    try {
      await authApi.updatePreferences(newPrefs)
    } catch (error) {
      localStorage.setItem(cacheKey, JSON.stringify(preferences))
      setPreferences(preferences)
      throw error
    }
  }

  const isBackendAvailable = (backend: string) => {
    if (!preferences?.available_backends) {
      return backend === 'aliyun'
    }
    return preferences.available_backends.includes(backend)
  }

  const changeLanguage = async (lang: 'zh-CN' | 'zh-TW' | 'en-US' | 'ja-JP' | 'ko-KR') => {
    loadFontsForLanguage(lang)
    await i18n.changeLanguage(lang)
    await updatePreferences({ language: lang })
  }

  return (
    <UserPreferencesContext.Provider
      value={{
        preferences,
        isLoading,
        updatePreferences,
        hasAliyunKey,
        refetchPreferences: fetchPreferences,
        isBackendAvailable,
        changeLanguage,
      }}
    >
      {children}
    </UserPreferencesContext.Provider>
  )
}
