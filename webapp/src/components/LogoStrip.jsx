import { useReveal } from '../hooks/useReveal'

/** Government sources the agent watches — asli scrape targets (8+) */
const LOGOS = [
  {
    name: 'BPPRA',
    art: (
      <>
        <circle cx="7" cy="7" r="3.4" />
        <circle cx="13.5" cy="13.5" r="3.4" />
      </>
    ),
  },
  {
    name: 'FPSC',
    art: (
      <>
        <rect x="2.5" y="3.5" width="15" height="3.6" rx="1.8" />
        <rect x="2.5" y="10" width="10.5" height="3.6" rx="1.8" />
      </>
    ),
  },
  {
    name: 'PPSC',
    art: <path d="M10 3 L17 16.5 L3 16.5 Z" />,
  },
  {
    name: 'BPSC',
    art: (
      <path
        d="M4.5 4.5 L15.5 15.5 M15.5 4.5 L4.5 15.5"
        stroke="currentColor"
        strokeWidth="3.2"
        fill="none"
        strokeLinecap="round"
      />
    ),
  },
  {
    name: 'KPPSC',
    art: <path d="M10 2 L12.1 7.9 L18 10 L12.1 12.1 L10 18 L7.9 12.1 L2 10 L7.9 7.9 Z" />,
  },
  {
    name: 'NJP',
    art: (
      <path
        d="M2.5 15.5 Q10 2.5 17.5 15.5"
        stroke="currentColor"
        strokeWidth="2.8"
        fill="none"
        strokeLinecap="round"
      />
    ),
  },
  {
    name: 'JobsCenter',
    art: (
      <>
        <rect x="2.5" y="2.5" width="15" height="15" rx="3.5" />
        <rect x="6.8" y="6.8" width="6.4" height="6.4" rx="1.6" fill="var(--bg)" />
      </>
    ),
  },
]

function SourceList({ duplicate = false }) {
  return (
    <ul className="logo-group" aria-hidden={duplicate || undefined}>
      {LOGOS.map(({ name, art }) => (
        <li className="logo-item" key={name}>
          <svg viewBox="0 0 20 20" aria-hidden="true">{art}</svg>
          {name}
        </li>
      ))}
    </ul>
  )
}

export default function LogoStrip() {
  const [ref, inView] = useReveal()

  return (
    <section className="logos" aria-label="Government sources we watch" tabIndex={0}>
      <div className={`wrap logo-row reveal ${inView ? 'in' : ''}`} ref={ref}>
        <SourceList />
        <SourceList duplicate />
      </div>
    </section>
  )
}
