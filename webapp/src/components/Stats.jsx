import { useCounter } from '../hooks/useCounter'
import { useReveal } from '../hooks/useReveal'

const STATS = [
  { target: 8, suffix: '+', label: 'Sources scraped' },
  { target: 99, suffix: '%', label: 'Duplicate filtering' },
  { target: 500, suffix: '+', label: 'Listings per day' },
  { target: 24, suffix: '/7', label: 'Monitoring' },
]

export function Stat({ target, suffix, label }) {
  const [ref, n] = useCounter(target)
  return (
    <div className="stat" ref={ref}>
      <b>
        {n}
        {suffix}
      </b>
      <span>{label}</span>
    </div>
  )
}

/** LIGHT: hero ke andar stats row (ref 1 — 30+ / 8yr / 40+) */
export function HeroStats() {
  const [ref, inView] = useReveal()
  return (
    <div
      className={`hero-stats reveal ${inView ? 'in' : ''}`}
      ref={ref}
      style={{ '--d': '1000ms' }}
    >
      {STATS.map((s) => (
        <Stat key={s.label} {...s} />
      ))}
    </div>
  )
}

/** DARK: alag stats section (light me CSS se hidden) */
export default function StatsSection() {
  return (
    <section className="stats">
      <div className="wrap stats-grid">
        {STATS.map((s) => (
          <Stat key={s.label} {...s} />
        ))}
      </div>
    </section>
  )
}
