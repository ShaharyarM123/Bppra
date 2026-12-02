import { useLayoutEffect } from 'react'
import Hero from './components/Hero'
import LogoStrip from './components/LogoStrip'
import Services from './components/Services'
import About from './components/About'
import StatsSection from './components/Stats'
import Contact from './components/Contact'

export default function HomePage() {
  useLayoutEffect(() => {
    const navigation = performance.getEntriesByType('navigation')[0]
    if (navigation?.type === 'back_forward') return

    const { hash, origin, pathname, search } = window.location
    // A section link clicked inside the site may arrive before React has mounted.
    if (hash && navigation?.type !== 'reload' && document.referrer.startsWith(origin + '/')) {
      document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: 'instant' })
      return
    }

    if (hash) window.history.replaceState(window.history.state, '', pathname + search)
    window.scrollTo({ top: 0, behavior: 'instant' })
  }, [])

  return (
    <>
      <Hero />
      <LogoStrip />
      <Services />
      <About />
      <StatsSection />
      <Contact />
    </>
  )
}
