import { useEffect, useMemo, useState } from 'react'
import { sourceImage } from '../lib/sourceImage'

const MOBILE_WIDTH = '(max-width: 768px)'
const PAGE_SIZE = 12
const dateFormat = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short' })

const parseDate = (value) => {
  if (!value) return null
  const local = /^(\d{2})-(\d{2})-(\d{4})$/.exec(String(value).trim())
  const date = local ? new Date(+local[3], +local[2] - 1, +local[1]) : new Date(value)
  return Number.isNaN(date.getTime()) ? null : date
}

const fmtDate = (value) => {
  const date = parseDate(value)
  if (!date) return String(value || '').slice(0, 10)
  return dateFormat.format(date)
}

const timeAgo = (iso) => {
  if (!iso) return ''
  const mins = Math.max(0, (Date.now() - new Date(iso).getTime()) / 60000)
  if (Number.isNaN(mins)) return ''
  if (mins < 1) return 'just now'
  if (mins < 60) return `${Math.floor(mins)}m ago`
  if (mins < 1440) return `${Math.floor(mins / 60)}h ago`
  return `${Math.floor(mins / 1440)}d ago`
}

const telHref = (phone) => 'tel:' + phone.replace(/[^\d+]/g, '')

const deadlineState = (job) => {
  const date = parseDate(job.last_date)
  if (!date) return 'none'
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const days = Math.round((date - today) / 86400000)
  if (days < 0) return 'expired'
  if (days <= 7) return 'soon'
  return 'upcoming'
}

// Saved jobs = everything the agent has already scraped into the local DB.
// Unlike the Live Scraping console, this list is never cleared by a new run.
export default function SavedJobs({ api }) {
  const { jobs, status, error, loading, newIds, refreshing, refreshMessage, refresh } = api
  const [q, setQ] = useState('')
  const [src, setSrc] = useState('all')
  const [cat, setCat] = useState('all')
  const [deadline, setDeadline] = useState('all')
  const [dateWindow, setDateWindow] = useState('all')
  const [sort, setSort] = useState('new')
  const [page, setPage] = useState(0)
  const [mobile, setMobile] = useState(() => window.matchMedia(MOBILE_WIDTH).matches)

  useEffect(() => {
    const media = window.matchMedia(MOBILE_WIDTH)
    const resize = () => setMobile(media.matches)
    media.addEventListener('change', resize)
    return () => media.removeEventListener('change', resize)
  }, [])

  const sources = useMemo(
    () => [...new Set(jobs.map((j) => j.source).filter(Boolean))].sort(),
    [jobs]
  )
  const categories = useMemo(
    () => [...new Set(jobs.map((j) => j.category).filter(Boolean))].sort(),
    [jobs]
  )

  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase()
    const cutoff = dateWindow === 'all' ? 0 : Date.now() - Number(dateWindow) * 86400000
    return jobs.filter((job) => {
      if (src !== 'all' && job.source !== src) return false
      if (cat !== 'all' && job.category !== cat) return false
      const state = deadlineState(job)
      if (deadline === 'active' && (state === 'expired' || state === 'none')) return false
      if (deadline !== 'all' && deadline !== 'active' && state !== deadline) return false
      if (cutoff) {
        const seen = new Date(job.first_seen).getTime()
        if (!Number.isFinite(seen) || seen < cutoff) return false
      }
      if (!term) return true
      return [job.title, job.source, job.category, job.contact_person,
        job.contact_email, job.contact_phone]
        .filter(Boolean).join(' ').toLowerCase().includes(term)
    })
  }, [jobs, q, src, cat, deadline, dateWindow])

  const visible = useMemo(() => {
    const list = [...filtered]
    if (sort === 'title') list.sort((a, b) => (a.title || '').localeCompare(b.title || ''))
    if (sort === 'deadline') {
      list.sort((a, b) => {
        const da = parseDate(a.last_date)
        const db = parseDate(b.last_date)
        if (!da && !db) return 0
        if (!da) return 1
        if (!db) return -1
        return da - db
      })
    }
    return list
  }, [filtered, sort])

  const start = mobile ? page * PAGE_SIZE : 0
  const pageItems = mobile ? visible.slice(start, start + PAGE_SIZE) : visible
  const hasFilters = Boolean(q) || src !== 'all' || cat !== 'all'
    || deadline !== 'all' || dateWindow !== 'all'

  const resetPage = (setter) => (event) => {
    setPage(0)
    setter(event.target.value)
  }
  const clearFilters = () => {
    setQ('')
    setSrc('all')
    setCat('all')
    setDeadline('all')
    setDateWindow('all')
    setPage(0)
  }

  return (
    <div className="saved-jobs">
      <div className="feed-bar" role="status" aria-live="polite">
        <span className={`feed-dot ${error ? 'off' : 'on'}`} aria-hidden="true" />
        <span className="feed-state">
          {error
            ? "Can't reach the jobs feed"
            : loading
              ? 'Loading saved jobs…'
              : `Saved · ${jobs.length} jobs in local DB`}
        </span>
        {status?.last_run && (
          <span className="feed-run">
            Last run {timeAgo(status.last_run.ran_at)} · {status.last_run.sources_ok.length} sources ok
          </span>
        )}
        <button className="feed-refresh" onClick={refresh} disabled={refreshing}>
          {refreshing ? 'Refreshing…' : '↻ Refresh'}
        </button>
        {refreshMessage && <span className="feed-feedback">{refreshMessage}</span>}
      </div>

      {jobs.length > 0 && (
        <div className="filter-bar" role="search">
          <input
            className="f-search"
            type="search"
            placeholder="Search title, contact, email…"
            value={q}
            onChange={resetPage(setQ)}
            aria-label="Search saved jobs"
          />
          <select className="f-select" value={src} onChange={resetPage(setSrc)}
            aria-label="Filter saved jobs by source">
            <option value="all">All sources</option>
            {sources.map((name) => <option key={name} value={name}>{name}</option>)}
          </select>
          <select className="f-select" value={cat} onChange={resetPage(setCat)}
            aria-label="Filter saved jobs by category">
            <option value="all">All categories</option>
            {categories.map((name) => <option key={name} value={name}>{name}</option>)}
          </select>
          <select className="f-select" value={deadline} onChange={resetPage(setDeadline)}
            aria-label="Filter saved jobs by deadline">
            <option value="all">Any deadline</option>
            <option value="active">Active only</option>
            <option value="soon">Due in 7 days</option>
            <option value="upcoming">Due later</option>
            <option value="expired">Expired</option>
            <option value="none">No deadline</option>
          </select>
          <select className="f-select" value={dateWindow} onChange={resetPage(setDateWindow)}
            aria-label="Filter saved jobs by first seen">
            <option value="all">Any date seen</option>
            <option value="7">Seen last 7 days</option>
            <option value="30">Seen last 30 days</option>
            <option value="90">Seen last 90 days</option>
          </select>
          <select className="f-select" value={sort} onChange={resetPage(setSort)}
            aria-label="Sort saved jobs">
            <option value="new">Newest first</option>
            <option value="deadline">Deadline soonest</option>
            <option value="title">Title A–Z</option>
          </select>
          <span className="f-count" aria-live="polite">
            {visible.length} of {jobs.length}
          </span>
          {hasFilters && <button className="f-clear" onClick={clearFilters}>✕ Clear</button>}
        </div>
      )}

      {loading && (
        <div className="grid jobs-grid" aria-hidden="true">
          {[0, 1, 2].map((i) => <div className="card job-skeleton" key={i} />)}
        </div>
      )}

      {!loading && jobs.length === 0 && (
        <div className="feed-empty">
          {error ? (
            <>
              <b>Can't reach the agent.</b>
              <p><code>python api_server.py</code> chalayen — feed apne aap reload ho jayega.</p>
            </>
          ) : (
            <>
              <b>Abhi koi job save nahi hui.</b>
              <p>Agent ka pehla run karein: <code>python main.py</code></p>
            </>
          )}
        </div>
      )}

      {!loading && jobs.length > 0 && visible.length === 0 && (
        <div className="feed-empty">
          <b>Koi job filters se match nahi hui.</b>
          <p>
            Dropdown badlein —{' '}
            <button className="link-btn" onClick={clearFilters}>sab saved jobs dikhayein</button>
          </p>
        </div>
      )}

      {!loading && pageItems.length > 0 && (
        <div className="grid jobs-grid">
          {pageItems.map((job) => (
            <article
              key={job.id}
              id={`saved-${job.id}`}
              className={`card job live-job ${newIds.has(job.id) ? 'is-new' : ''}`}
            >
              <div className="job-top">
                <img className="job-thumb" src={sourceImage(job.source)} alt="" loading="lazy" />
                <div className="job-badges">
                  <span className="job-src">{job.source}</span>
                  {job.category && <span className="job-cat">{job.category}</span>}
                  {newIds.has(job.id) && <span className="job-new" aria-label="New">NEW</span>}
                </div>
              </div>

              <h3>
                {job.url ? (
                  <a href={job.url} target="_blank" rel="noreferrer noopener">{job.title}</a>
                ) : job.title}
              </h3>

              <div className="job-meta">
                {job.posted_date && <span>Posted {fmtDate(job.posted_date)}</span>}
                {job.last_date && <span className="job-deadline">Apply by {fmtDate(job.last_date)}</span>}
                {job.first_seen && <span className="job-seen">Seen {timeAgo(job.first_seen)}</span>}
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

      {mobile && visible.length > PAGE_SIZE && (
        <div className="job-pages" role="group" aria-label="Saved job pages">
          <button className="feed-refresh" disabled={page === 0}
            onClick={() => setPage(page - 1)}>Previous</button>
          <span aria-live="polite">{start + 1}–{start + pageItems.length} of {visible.length}</span>
          <button className="feed-refresh" disabled={start + PAGE_SIZE >= visible.length}
            onClick={() => setPage(page + 1)}>Next</button>
        </div>
      )}
    </div>
  )
}
