import { useEffect, useState } from 'react'
import portrait from '../assets/hero-portrait.jpg'
import deskBg from '../assets/hero-desk.jpg'
import { HeroStats } from './Stats'
import { useTypewriter } from '../hooks/useTypewriter'

const TYPEWRITER_TEXTS = ['Welcome to HireLoom', 'Track Smarter. Apply Faster']

export default function Hero() {
  const [mounted, setMounted] = useState(false)
  const { displayedText } = useTypewriter(TYPEWRITER_TEXTS, 50, 1200, 30, false)

  // Page load par hero content reveal (double-rAF = paint ke baad)
  useEffect(() => {
    let raf2 = 0
    const raf1 = requestAnimationFrame(() => {
      raf2 = requestAnimationFrame(() => setMounted(true))
    })
    return () => {
      cancelAnimationFrame(raf1)
      if (raf2) cancelAnimationFrame(raf2)
    }
  }, [])

  const on = mounted ? 'in' : ''

  return (
    <section className="hero" id="top">
      {/* DARK: cinematic overhead-desk background (light me hidden) */}
      <div className="hero-bg" aria-hidden="true">
        <img src={deskBg} alt="" loading="eager" />
        <div className="hero-bg-veil" />
      </div>

      <div className="wrap">
        <div className="hero-panel">
          <div className="hero-copy">
            <span className={`eyebrow reveal ${on}`} style={{ '--d': '0ms' }}>
              ✦ Live: 8 sources watched
            </span>

            <h1 className="hero-title">
              {/* Invisible sizer preserves exact headline height so mobile layout never shifts */}
              <span className="hero-sizer" aria-hidden="true">
                Track Smarter. Apply Faster
              </span>
              <span
                className={`hero-word reveal ${on}`}
                style={{ '--d': '150ms' }}
              >
                {displayedText}
              </span>
            </h1>

            <p className={`reveal ${on}`} style={{ '--d': '700ms' }}>
              HireLoom watches government job boards and tender portals around the
              clock — deduplicated, structured, and delivered before deadlines hit.
            </p>

            <div className={`hero-actions reveal ${on}`} style={{ '--d': '850ms' }}>
              <a className="cta primary" href="/live-scraping/">
                ⚡ Start Agent Scraping →
              </a>
              <a className="cta ghost" href="/jobs/">
                Browse all jobs
              </a>
            </div>

            {/* LIGHT: stats inside hero (ref 1) */}
            <HeroStats />
          </div>

          {/* LIGHT: monochrome portrait + floating CTA card (ref 1) */}
          <div className="hero-visual">
            <img
              className="hero-portrait"
              src={portrait}
              alt="Job seeker portrait"
            />
            <a className="hero-float" href="/live-scraping/">
              <div>
                <span className="hf-kicker">Agent Live Scraping</span>
                <strong>⚡ Start Agent Scraping</strong>
                <p>Click here to watch the agent scrape jobs live in real time.</p>
              </div>
              <span className="hf-arrow" aria-hidden="true">▶</span>
            </a>
          </div>
        </div>
      </div>
    </section>
  )
}
