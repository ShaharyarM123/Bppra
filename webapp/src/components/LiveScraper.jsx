import { useEffect, useMemo, useState } from 'react'
import { useLiveScraper } from '../hooks/useLiveScraper'
import { useSaved } from '../hooks/useSaved'
import { useReminders } from '../hooks/useReminders'
import RemindButton from './RemindButton'
import StarButton from './StarButton'

const MOBILE_WIDTH = '(max-width: 768px)'
const PAGE_SIZE = 12
const dateFormat = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short' })

// Source -> thumbnail (same flat-SVG style as the Notices tab)
const SOURCE_IMAGES = {
  fpsc: '/sources/fpsc.svg',
  ppsc: '/sources/ppsc.svg',
  bpsc: '/sources/bpsc.svg',
  kppsc: '/sources/kppsc.svg',
  jobscenter: '/sources/jobscenter.svg',
  bppraofficial: '/sources/bppra-official.svg',
  googlenews: '/sources/google-news.svg',
  websearch: '/sources/web-search.svg',
}

const sourceKey = (name) => String(name || '').toLowerCase().replace(/[^a-z]/g, '')
const sourceImage = (name) => SOURCE_IMAGES[sourceKey(name)] || '/sources/generic-job.svg'

const fmtDate = (value) => {
  if (!value) return ''
  const localDate = /^(\d{2})-(\d{2})-(\d{4})$/.exec(value)
  const date = localDate
    ? new Date(+localDate[3], +localDate[2] - 1, +localDate[1])
    : new Date(value)
  if (Number.isNaN(date.getTime())) return String(value).slice(0, 10)
  return dateFormat.format(date)
}

const telHref = (phone) => 'tel:' + phone.replace(/[^\d+]/g, '')

export default function LiveScraper() {
  const { isRunning, stats, sources, jobs, error, startScraping } = useLiveScraper()
  const saved = useSaved('jobs')
  const reminders = useReminders('job')

  // Pending reminder wali job par ⏰ highlighted (list Jobs panel ke Reminders tab me).
  const remindedIds = useMemo(
    () => new Set(
      reminders.items
        .filter((r) => r.status === 'pending' || r.status === 'sending')
        .map((r) => r.item_id)
    ),
    [reminders.items]
  )
  const [starting, setStarting] = useState(false)
  const [q, setQ] = useState('')
  const [src, setSrc] = useState('all')
  const [page, setPage] = useState(0)
  const [mobile, setMobile] = useState(() => window.matchMedia(MOBILE_WIDTH).matches)

  useEffect(() => {
    const media = window.matchMedia(MOBILE_WIDTH)
    const resize = () => setMobile(media.matches)
    media.addEventListener('change', resize)
    return () => media.removeEventListener('change', resize)
  }, [])

  const handleStart = async () => {
    setStarting(true)
    try {
      await startScraping()
    } catch {
      // error handled in hook
    } finally {
      setStarting(false)
    }
  }

  const sourceKeys = Object.keys(sources)

  const jobSources = useMemo(
    () => [...new Set(jobs.map((j) => j.source).filter(Boolean))].sort(),
    [jobs]
  )

  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase()
    return jobs.filter((job) => {
      if (src !== 'all' && job.source !== src) return false
      if (!term) return true
      return [job.title, job.source, job.category, job.contact_person,
        job.contact_email, job.contact_phone]
        .filter(Boolean).join(' ').toLowerCase().includes(term)
    })
  }, [jobs, q, src])

  const start = mobile ? page * PAGE_SIZE : 0
  const visible = mobile ? filtered.slice(start, start + PAGE_SIZE) : filtered
  const hasFilters = Boolean(q) || src !== 'all'

  const resetPage = (setter) => (event) => {
    setPage(0)
    setter(event.target.value)
  }
  const clearFilters = () => {
    setQ('')
    setSrc('all')
    setPage(0)
  }

  return (
    <section className="live-scraper-section" style={{ padding: '3rem 0 6rem' }}>
      <div className="wrap">
        {/* Breadcrumb / Top Bar */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem', flexWrap: 'wrap', gap: '1rem' }}>
          <div>
            <span className="eyebrow" style={{ display: 'inline-block', marginBottom: '0.4rem' }}>
              ✦ Live Agent Console
            </span>
            <h1 style={{ fontSize: 'clamp(2rem, 4vw, 2.8rem)', margin: 0 }}>
              Agent Live Scraping Engine
            </h1>
          </div>

          <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
            <a href="/jobs/" className="cta ghost" style={{ padding: '0.65rem 1.25rem', fontSize: '0.9rem' }}>
              View All Jobs Feed ({stats.total_in_db}) →
            </a>
            <button
              onClick={handleStart}
              disabled={isRunning || starting}
              className="cta primary"
              style={{
                padding: '0.75rem 1.5rem',
                fontSize: '1rem',
                fontWeight: 600,
                display: 'inline-flex',
                alignItems: 'center',
                gap: '0.5rem',
                cursor: isRunning ? 'not-allowed' : 'pointer',
                opacity: isRunning ? 0.7 : 1,
              }}
            >
              {isRunning ? (
                <>
                  <span className="live-spin" style={{ display: 'inline-block' }}>⟳</span> Scraping in progress…
                </>
              ) : starting ? (
                'Initiating…'
              ) : (
                '⚡ Start Agent Scraping'
              )}
            </button>
          </div>
        </div>

        {error && (
          <div style={{ background: 'rgba(239, 68, 68, 0.15)', color: '#ef4444', padding: '0.75rem 1.25rem', borderRadius: '10px', marginBottom: '1.5rem', border: '1px solid rgba(239,68,68,0.3)' }}>
            ⚠️ {error}
          </div>
        )}

        {/* Real-time Status Card Bar */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
            gap: '1rem',
            marginBottom: '2rem',
          }}
        >
          <div className="card" style={{ padding: '1.25rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-2)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Agent Status</span>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginTop: '0.4rem' }}>
              <span
                style={{
                  width: '10px',
                  height: '10px',
                  borderRadius: '50%',
                  background: isRunning ? '#10b981' : '#6b7280',
                  boxShadow: isRunning ? '0 0 10px #10b981' : 'none',
                  animation: isRunning ? 'pulse 1.5s infinite' : 'none',
                }}
              />
              <strong style={{ fontSize: '1.2rem' }}>
                {isRunning ? 'Actively Scraping' : stats.finished_at ? 'Cycle Completed' : 'Ready / Idle'}
              </strong>
            </div>
          </div>

          <div className="card" style={{ padding: '1.25rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-2)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Total in Database</span>
            <div style={{ marginTop: '0.4rem' }}>
              <strong style={{ fontSize: '1.5rem', color: 'var(--text)' }}>{stats.total_in_db}</strong>
              <span style={{ fontSize: '0.85rem', color: 'var(--text-2)', marginLeft: '0.35rem' }}>jobs</span>
            </div>
          </div>

          <div className="card" style={{ padding: '1.25rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-2)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Scraped This Session</span>
            <div style={{ marginTop: '0.4rem' }}>
              <strong style={{ fontSize: '1.5rem', color: isRunning ? '#10b981' : 'var(--text)' }}>
                {stats.session_scraped}
              </strong>
              <span style={{ fontSize: '0.85rem', color: 'var(--text-2)', marginLeft: '0.35rem' }}>found</span>
            </div>
          </div>

          <div className="card" style={{ padding: '1.25rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-2)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>New Jobs Saved</span>
            <div style={{ marginTop: '0.4rem' }}>
              <strong style={{ fontSize: '1.5rem', color: stats.new_saved > 0 ? '#10b981' : 'var(--text)' }}>
                +{stats.new_saved}
              </strong>
              <span style={{ fontSize: '0.85rem', color: 'var(--text-2)', marginLeft: '0.35rem' }}>added</span>
            </div>
          </div>
        </div>

        {/* Sources Live Grid */}
        <div style={{ marginBottom: '2.5rem' }}>
          <h2 style={{ fontSize: '1.25rem', marginBottom: '1rem', fontWeight: 600 }}>
            Watched Portals & Live Scraping Status
          </h2>
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))',
              gap: '1rem',
            }}
          >
            {sourceKeys.map((key) => {
              const srcInfo = sources[key] || {}
              const isSrcRunning = srcInfo.status === 'running'
              const isSrcDone = srcInfo.status === 'completed'
              const isSrcFailed = srcInfo.status === 'failed'

              let badgeBg = 'rgba(107, 114, 128, 0.15)'
              let badgeColor = 'var(--text-2)'
              let badgeText = 'Waiting'

              if (isSrcRunning) {
                badgeBg = 'rgba(59, 130, 246, 0.2)'
                badgeColor = '#3b82f6'
                badgeText = 'Scraping…'
              } else if (isSrcDone) {
                badgeBg = 'rgba(16, 185, 129, 0.2)'
                badgeColor = '#10b981'
                badgeText = `✓ ${srcInfo.count} found`
              } else if (isSrcFailed) {
                badgeBg = 'rgba(239, 68, 68, 0.2)'
                badgeColor = '#ef4444'
                badgeText = 'Retry / Skipped'
              }

              return (
                <div
                  key={key}
                  className="card"
                  style={{
                    padding: '1rem',
                    border: isSrcRunning ? '1px solid #3b82f6' : '1px solid var(--border)',
                    transition: 'border 0.3s ease',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <strong style={{ fontSize: '0.95rem' }}>{srcInfo.name || key}</strong>
                    <span
                      style={{
                        fontSize: '0.75rem',
                        fontWeight: 600,
                        padding: '0.2rem 0.6rem',
                        borderRadius: '999px',
                        background: badgeBg,
                        color: badgeColor,
                      }}
                    >
                      {badgeText}
                    </span>
                  </div>
                  {srcInfo.error && (
                    <p style={{ margin: '0.4rem 0 0', fontSize: '0.75rem', color: '#ef4444', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={srcInfo.error}>
                      {srcInfo.error}
                    </p>
                  )}
                </div>
              )
            })}
          </div>
        </div>

        {/* Discovered jobs — Jobs-page style cards with source thumbnails */}
        {jobs.length > 0 && (
          <div className="filter-bar" role="search">
            <input
              className="f-search"
              type="search"
              placeholder="Search title, source, contact…"
              value={q}
              onChange={resetPage(setQ)}
              aria-label="Search discovered jobs"
            />
            <select
              className="f-select"
              value={src}
              onChange={resetPage(setSrc)}
              aria-label="Filter by source"
            >
              <option value="all">All scraped sources</option>
              {jobSources.map((name) => (
                <option key={name} value={name}>{name}</option>
              ))}
            </select>
            <span className="f-count" aria-live="polite">
              {filtered.length} of {jobs.length}
            </span>
            {hasFilters && (
              <button className="f-clear" onClick={clearFilters}>✕ Clear</button>
            )}
          </div>
        )}

        {jobs.length === 0 && (
          <div className="feed-empty">
            <b>{isRunning ? 'Scraping… jobs are streaming in.' : 'Abhi is session me koi job discover nahi hui.'}</b>
            <p>
              <button className="link-btn" onClick={handleStart} disabled={isRunning || starting}>
                ⚡ Start Agent Scraping
              </button>{' '}
              — jobs yahan live cards me aa jayengi.
            </p>
          </div>
        )}

        {jobs.length > 0 && filtered.length === 0 && (
          <div className="feed-empty">
            <b>Koi job filters se match nahi hui.</b>
            <p>
              Search ya source badlein —{' '}
              <button className="link-btn" onClick={clearFilters}>sab jobs dikhayein</button>
            </p>
          </div>
        )}

        {visible.length > 0 && (
          <div className="grid jobs-grid live-jobs-grid">
            {visible.map((job) => (
              <article
                key={job.id}
                id={`live-${job.id}`}
                className={`card job live-job ${job.is_new ? 'is-new' : ''}`}
              >
                <div className="job-top">
                  <img className="job-thumb" src={sourceImage(job.source)} alt="" loading="lazy" />
                  <div className="job-badges">
                    <span className="job-src">{job.source}</span>
                    {job.category && <span className="job-cat">{job.category}</span>}
                    {job.is_new && <span className="job-new" aria-label="New">NEW</span>}
                  </div>
                  <div className="card-actions">
                    <StarButton on={saved.has(job.id)} onToggle={() => saved.toggle(job.id)} />
                    <RemindButton
                      kind="job"
                      item={{ id: job.id, title: job.title, url: job.url }}
                      hasPending={remindedIds.has(String(job.id))}
                      busy={reminders.busy}
                      onCreate={reminders.create}
                    />
                  </div>
                </div>

                <h3>
                  {job.url ? (
                    <a href={job.url} target="_blank" rel="noreferrer noopener">{job.title}</a>
                  ) : (
                    job.title
                  )}
                </h3>

                <div className="job-meta">
                  {job.posted_date && <span>Posted {fmtDate(job.posted_date)}</span>}
                  {job.last_date && <span className="job-deadline">Apply by {fmtDate(job.last_date)}</span>}
                </div>

                {job.quota_note && (
                  <span className={job.quota_note === 'Balochistan eligible' ? 'job-quota confirmed' : 'job-quota'}>
                    {job.quota_note}
                  </span>
                )}

                {(job.contact_person || job.contact_phone || job.contact_email) && (
                  <div className="job-contact" aria-label="Apply info">
                    {job.contact_person && <span className="jc-person">👤 {job.contact_person}</span>}
                    {job.contact_phone && (
                      <a className="jc-phone" href={telHref(job.contact_phone)}>☎ {job.contact_phone}</a>
                    )}
                    {job.contact_email && (
                      <a className="jc-mail" href={`mailto:${job.contact_email}`}>✉ {job.contact_email}</a>
                    )}
                  </div>
                )}

                {job.url && (
                  <a className="job-apply" href={job.url} target="_blank" rel="noreferrer noopener">
                    View posting ↗
                  </a>
                )}
              </article>
            ))}
          </div>
        )}

        {mobile && filtered.length > PAGE_SIZE && (
          <div className="job-pages" role="group" aria-label="Discovered job pages">
            <button className="feed-refresh" disabled={page === 0}
              onClick={() => setPage(page - 1)}>Previous</button>
            <span aria-live="polite">{start + 1}–{start + visible.length} of {filtered.length}</span>
            <button className="feed-refresh" disabled={start + PAGE_SIZE >= filtered.length}
              onClick={() => setPage(page + 1)}>Next</button>
          </div>
        )}
      </div>
    </section>
  )
}
