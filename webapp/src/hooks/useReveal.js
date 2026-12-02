import { useEffect, useRef, useState } from 'react'

/**
 * Scroll-reveal hook — element tab tak hidden jab tak viewport me na aaye.
 * GPU-friendly: sirf opacity + transform (compositor par smooth).
 */
export function useReveal(options = {}) {
  const ref = useRef(null)
  const [inView, setInView] = useState(false)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    if (typeof IntersectionObserver === 'undefined') {
      setInView(true)
      return
    }
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setInView(true)
          io.disconnect() // ek baar reveal = re-trigger nahi
        }
      },
      { threshold: 0.15, rootMargin: '0px 0px -8% 0px', ...options }
    )
    io.observe(el)
    return () => io.disconnect()
  }, [])

  return [ref, inView]
}

/**
 * Multiple items stagger ke liye — har item ka ref + delay.
 */
export function useStaggerReveal(count) {
  const refs = useRef([])
  const [visible, setVisible] = useState(() => Array(count).fill(false))

  useEffect(() => {
    if (typeof IntersectionObserver === 'undefined') {
      setVisible(Array(count).fill(true))
      return
    }
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            const i = Number(e.target.dataset.idx)
            setVisible((v) => (v[i] ? v : v.map((x, j) => (j === i ? true : x))))
            io.unobserve(e.target)
          }
        })
      },
      { threshold: 0.15, rootMargin: '0px 0px -6% 0px' }
    )
    refs.current.forEach((el) => el && io.observe(el))
    return () => io.disconnect()
  }, [count])

  return [refs, visible]
}
