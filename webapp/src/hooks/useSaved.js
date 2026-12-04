import { useCallback, useEffect, useState } from 'react'

const KEY_FOR = { jobs: 'hireloom.savedJobs', notices: 'hireloom.savedNotices' }

const read = (key) => {
  try {
    const raw = JSON.parse(localStorage.getItem(key) || '[]')
    return Array.isArray(raw) ? raw.map(String) : []
  } catch {
    return []
  }
}

// Star/save list — jobs aur notices ke liye alag-alag storage.
export function useSaved(kind) {
  const key = KEY_FOR[kind] || KEY_FOR.jobs
  const [ids, setIds] = useState(() => new Set(read(key)))

  // Doosre tab me badlav aaye to yahan bhi update ho jaye.
  useEffect(() => {
    const onStorage = (event) => {
      if (event.key === key) setIds(new Set(read(key)))
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [key])

  const toggle = useCallback((id) => {
    setIds((prev) => {
      const next = new Set(prev)
      const keyId = String(id)
      if (next.has(keyId)) next.delete(keyId)
      else next.add(keyId)
      try {
        localStorage.setItem(key, JSON.stringify([...next]))
      } catch {
        // storage blocked — state abhi bhi kaam karegi
      }
      return next
    })
  }, [key])

  const has = useCallback((id) => ids.has(String(id)), [ids])

  return { ids, has, toggle, count: ids.size }
}
