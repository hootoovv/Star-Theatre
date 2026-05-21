import { defineStore } from 'pinia'
import { ref, watch } from 'vue'

export const useThemeStore = defineStore('theme', () => {
  const isDark = ref<boolean>(false)

  // Initialize from localStorage
  const saved = localStorage.getItem('startheatre-theme')
  if (saved !== null) {
    isDark.value = saved === 'dark'
  } else {
    // Check system preference
    isDark.value = window.matchMedia('(prefers-color-scheme: dark)').matches
  }

  function applyTheme() {
    if (isDark.value) {
      document.documentElement.setAttribute('data-theme', 'dark')
      document.documentElement.classList.add('dark')
    } else {
      document.documentElement.setAttribute('data-theme', 'light')
      document.documentElement.classList.remove('dark')
    }
  }

  // Apply on init
  applyTheme()

  function toggleTheme() {
    isDark.value = !isDark.value
    applyTheme()
  }

  // Persist to localStorage
  watch(isDark, (val) => {
    localStorage.setItem('startheatre-theme', val ? 'dark' : 'light')
  })

  return { isDark, toggleTheme }
})
