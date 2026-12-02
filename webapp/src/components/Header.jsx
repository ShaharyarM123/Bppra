import { useEffect, useState } from 'react'
import { useTheme } from '../hooks/useTheme'
import ThemeToggle from './ThemeToggle'
import NotificationBell from './NotificationBell'

const LINKS = [
  { href: '/#services', label: 'Features' },
  { href: '/jobs/', label: 'Jobs' },
  { href: '/notices/', label: 'Notices' },
  { href: '/live-scraping/', label: '⚡ Live Scraping' },
  { href: '/#about', label: 'About' },
  { href: '/#contact', label: 'Contact' },
]

export default function Header({ jobsPage, livePage, noticesPage }) {
  const { theme } = useTheme()
  const [open, setOpen] = useState(false)
  const [scrolled, setScrolled] = useState(false)
  const [active, setActive] = useState('')

  useEffect(() => {
    let raf = 0
    const onScroll = () => {
      if (raf) return
      raf = requestAnimationFrame(() => {
        raf = 0
        setScrolled(window.scrollY > 8)
        if (jobsPage || livePage || noticesPage) return
        let current = ''
        for (const l of LINKS) {
          if (!l.href.startsWith('/#')) continue
          const el = document.getElementById(l.href.slice(2))
          if (el && el.getBoundingClientRect().top <= 120) current = l.href
        }
        setActive(current)
      })
    }
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => {
      window.removeEventListener('scroll', onScroll)
      if (raf) cancelAnimationFrame(raf)
    }
  }, [jobsPage, livePage, noticesPage])

  return (
    <header className={scrolled ? 'scrolled' : ''}>
      <div className="wrap bar">
        <a className="logo" href="/">
          HireLoom
        </a>

        <nav className={open ? 'open' : ''} onClick={() => setOpen(false)}>
          {LINKS.map((link) => {
            const current = livePage
              ? link.href === '/live-scraping/'
              : noticesPage
                ? link.href === '/notices/'
                : (jobsPage ? link.href === '/jobs/' : active === link.href)
            return (
              <a key={link.href} href={link.href} className={current ? 'active' : ''}
                aria-current={current ? 'page' : undefined}>
                {link.label}
              </a>
            )
          })}

          {/* Mobile-only theme option — sirf menu drawer me (≤900px).
              stopPropagation: click par menu band NAHI hoga. */}
          <div
            className="menu-theme"
            onClick={(e) => e.stopPropagation()}
          >
            <span className="menu-theme-label">
              {theme === 'dark' ? 'Dark mode' : 'Light mode'}
            </span>
            <ThemeToggle />
          </div>
        </nav>

        <div className="header-actions">
          <a className="talk-link" href="/#contact">
            Let's talk <span aria-hidden="true">↗</span>
          </a>
          <NotificationBell />
          <ThemeToggle />
          <button
            className="menu-btn"
            onClick={() => setOpen((o) => !o)}
            aria-label="Menu"
            aria-expanded={open}
          >
            {open ? '✕' : '☰'}
          </button>
        </div>
      </div>
    </header>
  )
}
