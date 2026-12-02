import { useEffect, useState, useCallback } from 'react'

const KEY = 'yc-theme' // 'light' | 'dark'

/**
 * Dual-theme controller.
 * - html[data-theme] pehle se inline script (index.html) me set ho chuka hota hai
 *   → first paint par koi flash nahi.
 * - User toggle localStorage me save karta hai → next visit restore.
 * - Saved preference NA ho toh OS prefers-color-scheme respect hota hai
 *   (aur OS change par bhi sirf tab apply hota hai jab tak user ne khud choose na kiya).
 * - Toggle par 350ms cross-fade ke liye 'theme-anim' class lagti hai.
 */
function readThemeAttr() {
  return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light'
}

export function useTheme() {
  const [theme, setTheme] = useState(readThemeAttr)

  // Attribute sync (inline script already set it; toggle ke baad re-set)
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  // Multi-instance sync: koi aur instance (Header / menu toggle) attribute
  // badale toh yeh instance bhi update ho — MutationObserver se.
  useEffect(() => {
    const root = document.documentElement
    const mo = new MutationObserver(() => setTheme(readThemeAttr()))
    mo.observe(root, { attributes: true, attributeFilter: ['data-theme'] })
    return () => mo.disconnect()
  }, [])

  // OS preference: sirf tab apply jab user ki saved choice NA ho
  useEffect(() => {
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = (e) => {
      let saved = null
      try {
        saved = localStorage.getItem(KEY)
      } catch {}
      if (saved !== 'dark' && saved !== 'light') {
        setTheme(e.matches ? 'dark' : 'light')
      }
    }
    mq.addEventListener?.('change', onChange)
    return () => mq.removeEventListener?.('change', onChange)
  }, [])

  const toggle = useCallback(() => {
    setTheme((prev) => {
      const next = prev === 'dark' ? 'light' : 'dark'
      try {
        localStorage.setItem(KEY, next) // persist
      } catch {}
      // 350ms ke liye transition class (colors cross-fade, flash nahi)
      const root = document.documentElement
      root.classList.add('theme-anim')
      window.setTimeout(() => root.classList.remove('theme-anim'), 420)
      return next
    })
  }, [])

  const icon = theme === 'dark' ? '☀️' : '🌙'
  const label = theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'

  return { theme, icon, label, toggle }
}
