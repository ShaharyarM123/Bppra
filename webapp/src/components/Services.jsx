import { useRef } from 'react'
import { useReveal, useStaggerReveal } from '../hooks/useReveal'

const SERVICES = [
  { ico: '⚡', title: 'Multi-Source Scraping', desc: 'Scans official job boards and tender portals across 8+ government sources, around the clock.' },
  { ico: '📱', title: 'Structured Listings', desc: 'Titles, departments, deadlines, and eligibility parsed into clean, searchable cards.' },
  { ico: '🎨', title: 'Smart Deduplication', desc: 'The same job posted five times shows up once — duplicates merged automatically.' },
  { ico: '🔍', title: 'Contact Extraction', desc: 'Application emails, phone numbers, and office addresses pulled straight from each posting.' },
  { ico: '🛡️', title: 'Reliable Retries', desc: 'Every source fetched with uniform 3-try retries — one flaky site never breaks the run.' },
  { ico: '🤝', title: 'Deadline Alerts', desc: 'New match? You hear about it first — before the closing-date rush begins.' },
]

export default function Services() {
  const [refs, visible] = useStaggerReveal(SERVICES.length)
  const [headRef, headIn] = useReveal()
  const gridRef = useRef(null)

  // Card ke upar mouse position se subtle glow follow kare
  // (rAF-throttled — har pointermove par style write nahi)
  const onMove = (e) => {
    const card = e.currentTarget
    if (card._raf) return
    const { clientX, clientY } = e
    card._raf = requestAnimationFrame(() => {
      card._raf = 0
      const r = card.getBoundingClientRect()
      card.style.setProperty('--mx', `${clientX - r.left}px`)
      card.style.setProperty('--my', `${clientY - r.top}px`)
    })
  }

  return (
    <section className="services" id="services" ref={gridRef}>
      <div className="wrap">
        <div className={`sec-head reveal ${headIn ? 'in' : ''}`} ref={headRef}>
          <span className="tag">What it does</span>
          <h2>From raw HTML to your shortlist</h2>
          <p>Everything between a government portal and a job you can actually apply to.</p>
        </div>

        <div className="grid">
          {SERVICES.map((s, i) => (
            <article
              key={s.title}
              className={`card ${visible[i] ? 'reveal-z in' : 'reveal-z'}`}
              style={{ '--d': `${i * 90}ms` }}
              ref={(el) => {
                refs.current[i] = el
              }}
              data-idx={i}
              onPointerMove={onMove}
            >
              <div className="ico" aria-hidden="true">{s.ico}</div>
              <h3>{s.title}</h3>
              <p>{s.desc}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  )
}
