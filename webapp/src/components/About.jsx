import { useReveal } from '../hooks/useReveal'

const CHECKS = [
  'Every source fetched with 3-try retries',
  'Duplicates merged before they reach you',
  'Deadlines and contacts on every listing',
  'Zero paid tools — open source throughout',
]

export default function About() {
  const [headRef, headIn] = useReveal()
  const [visRef, visIn] = useReveal()
  const on = headIn ? 'in' : ''

  return (
    <section className="about" id="about">
      <div className="wrap about-grid">
        <div>
          <span className={`tag reveal ${on}`} ref={headRef}>
            Why HireLoom
          </span>
          <h2 className={`reveal ${on}`} style={{ '--d': '80ms' }}>
            Job hunting without the tab overload
          </h2>
          <p className={`reveal ${on}`} style={{ '--d': '160ms' }}>
            We got tired of refreshing ten government portals every morning — so
            we built an agent that does it for us. One feed, deduplicated and
            structured, updated while you sleep.
          </p>
          <ul className="checks">
            {CHECKS.map((c, i) => (
              <li
                key={c}
                className={`reveal ${on}`}
                style={{ '--d': `${240 + i * 90}ms` }}
              >
                {c}
              </li>
            ))}
          </ul>
        </div>

        <div
          className={`about-visual reveal-z ${visIn ? 'in' : ''}`}
          ref={visRef}
          style={{ '--d': '120ms' }}
        >
          <div className="ring" aria-hidden="true" />
          <div className="big">
            24/7<span> watching
            </span>
          </div>
        </div>
      </div>
    </section>
  )
}
