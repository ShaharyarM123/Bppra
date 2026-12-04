import { useReveal } from '../hooks/useReveal'
import SubscribeBox from './SubscribeBox'

export default function Footer() {
  const [ref, inView] = useReveal()

  return (
    <footer>
      <div className="wrap" ref={ref}>
        <div className={`f-grid reveal ${inView ? 'in' : ''}`}>
          <div>
            <a className="logo" href="/">
              <span className="dot" aria-hidden="true" />
              HireLoom
            </a>
            <p>Government jobs and tenders, scraped around the clock — deduplicated and delivered.</p>
          </div>
          <nav className="f-links" aria-label="Footer">
            <a href="/#services">Features</a>
            <a href="/jobs/">Jobs</a>
            <a href="/notices/">Notices</a>
            <a href="/#about">About</a>
            <a href="/#contact">Contact</a>
            <a href="#top">Back to top ↑</a>
          </nav>
          <SubscribeBox />
        </div>
        <div className={`copy reveal ${inView ? 'in' : ''}`} style={{ '--d': '120ms' }}>
          <span>© {new Date().getFullYear()} HireLoom. All rights reserved.</span>
          <span>Built with React + Vite</span>
        </div>
      </div>
    </footer>
  )
}
