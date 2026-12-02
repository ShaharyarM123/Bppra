import { useEffect, useState, useRef } from 'react'

/**
 * Mobile-optimized typewriter effect hook for HireLoom
 * - Smoothly types through the texts sequence
 * - loop=false: types once on visit/refresh and rests on the final text
 * - Zero layout shift and zero background CPU/battery usage once complete
 * - Respects prefers-reduced-motion for instant text display
 */
export function useTypewriter(
  texts = ['Welcome to HireLoom', 'Track Smarter. Apply Faster'],
  typingSpeed = 50,
  pauseDuration = 1200,
  deletingSpeed = 30,
  loop = false
) {
  const finalText = texts[texts.length - 1] || ''
  const textsRef = useRef(texts)
  textsRef.current = texts

  // Detect prefers-reduced-motion
  const prefersReducedMotion =
    typeof window !== 'undefined' &&
    window.matchMedia &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches

  const [displayedText, setDisplayedText] = useState(
    prefersReducedMotion ? finalText : ''
  )
  const [isDone, setIsDone] = useState(prefersReducedMotion)

  useEffect(() => {
    if (prefersReducedMotion) {
      setDisplayedText(finalText)
      setIsDone(true)
      return
    }

    let textIdx = 0
    let charIdx = 0
    let isDeleting = false
    let timer = null
    let isCancelled = false

    // Small delay (250ms) to sync with hero reveal transition
    const startDelay = 250

    const step = () => {
      if (isCancelled) return

      const currentList = textsRef.current
      const currentTarget = currentList[textIdx] || ''

      if (!isDeleting) {
        // Typing characters
        if (charIdx < currentTarget.length) {
          charIdx += 1
          setDisplayedText(currentTarget.slice(0, charIdx))
          timer = setTimeout(step, typingSpeed)
        } else {
          // Finished typing current text
          const isLast = textIdx === currentList.length - 1
          if (isLast && !loop) {
            setIsDone(true)
            return
          }
          // Pause before deleting
          timer = setTimeout(() => {
            isDeleting = true
            step()
          }, pauseDuration)
        }
      } else {
        // Deleting characters
        if (charIdx > 0) {
          charIdx -= 1
          setDisplayedText(currentTarget.slice(0, charIdx))
          timer = setTimeout(step, deletingSpeed)
        } else {
          // Fully deleted
          isDeleting = false
          if (textIdx < currentList.length - 1) {
            textIdx += 1
          } else if (loop) {
            textIdx = 0
          } else {
            setIsDone(true)
            return
          }
          // Pause briefly before typing next phrase
          timer = setTimeout(step, 180)
        }
      }
    }

    timer = setTimeout(step, startDelay)

    return () => {
      isCancelled = true
      if (timer) clearTimeout(timer)
    }
  }, [typingSpeed, pauseDuration, deletingSpeed, loop, prefersReducedMotion, finalText])

  return { displayedText, isDone, showCursor: !isDone }
}
