import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { SOFTWARE_LABEL, isSoftwareJob } from '../lib/software'
import { getProfession, saveProfession } from '../lib/profession'
import { useSaved } from '../hooks/useSaved'
import { useReminders } from '../hooks/useReminders'
import ProfessionGate from './ProfessionGate'
import SavedJobs from './SavedJobs'
import RemindersList from './RemindersList'
import RemindButton from './RemindButton'
import StarButton from './StarButton'

const MOBILE_WIDTH = '(max-width: 768px)'
const PAGE_SIZE = 8
const dateFormat = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short' })
const linkedJob = () => window.location.hash.startsWith('#job-') ? window.location.hash.slice(5) : ''

const fmtDate = (s) => {
  if (!s) return ''
  const localDate = /^(\d{2})-(\d{2})-(\d{4})$/.exec(s)
  const d = localDate ? new Date(+localDate[3], +localDate[2] - 1, +localDate[1]) : new Date(s)
  if (Number.isNaN(d.getTime())) return String(s).slice(0, 10)
  return dateFormat.format(d)
}

const timeAgo = (iso) => {
  if (!iso) return ''
  const mins = Math.max(0, (Date.now() - new Date(iso).getTime()) / 60000)
  if (mins < 1) return 'just now'
  if (mins < 60) return `${Math.floor(mins)}m ago`
  if (mins < 1440) return `${Math.floor(mins / 60)}h ago`
  return `${Math.floor(mins / 1440)}d ago`
}

const telHref = (p) => 'tel:' + p.replace(/[^\d+]/g, '')

export default function Jobs({ api, notify }) {
  const { jobs, status, error, loading, newIds, refreshing, refreshMessage, refresh } = api
  const [q, setQ] = useState('')
  const [src, setSrc] = useState('all')
  // Category dropdown hi profession hai — gate tab tak dikhta hai jab tak set na ho.
  const [cat, setCat] = useState(() => getProfession() || 'all')
  const [profSet, setProfSet] = useState(() => getProfession() !== null)
  const [view, setView] = useState('all')
  const saved = useSaved('jobs')
  const reminders = useReminders('job')
  const [mobile, setMobile] = useState(() => window.matchMedia(MOBILE_WIDTH).matches)
  const [anchor, setAnchor] = useState(linkedJob)
  const scrollTarget = useRef(anchor)
  const grid = useRef(null)

  useEffect(() => {
    const media = window.matchMedia(MOBILE_WIDTH)
    const resize = () => setMobile(media.matches)
    const followLink = () => {
      const id = linkedJob()
      if (!id) return
      scrollTarget.current = id
      setAnchor(id)
      setQ('')
      setSrc('all')
      setCat('all')
    }
    media.addEventListener('change', resize)
    window.addEventListener('hashchange', followLink)
    return () => {
      media.removeEventListener('change', resize)
      window.removeEventListener('hashchange', followLink)
    }
  }, [])

  const sources = useMemo(
    () => [...new Set(jobs.map((j) => j.source).filter(Boolean))].sort(),
    [jobs]
  )
  const categories = useMemo(() => {
    const names = new Set(jobs.map((j) => j.category).filter(Boolean))
    names.delete('IT & Computer')
    if (jobs.some(isSoftwareJob)) names.add(SOFTWARE_LABEL)
    return [...names].sort((a, b) => {
      if (a === SOFTWARE_LABEL) return -1
      if (b === SOFTWARE_LABEL) return 1
      return a.localeCompare(b)
    })
  }, [jobs])

  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase()
    return jobs.filter((j) => {
      if (src !== 'all' && j.source !== src) return false
      if (cat === SOFTWARE_LABEL) {
        if (!isSoftwareJob(j)) return false
      } else if (cat !== 'all' && j.category !== cat) {
        return false
      }
      if (!term) return true
      return (
        (j.title || '').toLowerCase().includes(term) ||
        (j.contact_person || '').toLowerCase().includes(term) ||
        (j.contact_email || '').toLowerCase().includes(term) ||
        (j.contact_phone || '').includes(term) ||
        (j.source || '').toLowerCase().includes(term)
      )
    })
  }, [jobs, q, src, cat])

  // Profession ke mutabiq total (search/source se pehle wala count)
  const profCount = useMemo(
    () => jobs.filter((j) => {
      if (cat === 'all') return true
      if (cat === SOFTWARE_LABEL) return isSoftwareJob(j)
      return j.category === cat
    }).length,
    [jobs, cat]
  )

  const starredJobs = useMemo(
    () => jobs.filter((j) => saved.ids.has(String(j.id))),
    [jobs, saved.ids]
  )

  // Jis job par abhi pending reminder hai — us par ⏰ highlighted dikhega.
  const remindedIds = useMemo(
    () => new Set(
      reminders.items
        .filter((r) => r.status === 'pending' || r.status === 'sending')
        .map((r) => r.item_id)
    ),
    [reminders.items]
  )

  const page = mobile ? Math.floor(Math.max(0, filtered.findIndex((job) => job.id === anchor)) / PAGE_SIZE) : 0
  const start = page * PAGE_SIZE
  const visibleJobs = mobile ? filtered.slice(start, start + PAGE_SIZE) : filtered

  useLayoutEffect(() => {
    if (loading || !scrollTarget.current) return
    const target = document.getElementById('job-' + scrollTarget.current) || grid.current
    if (target) {
      target.focus({ preventScroll: true })
      target.scrollIntoView({ block: 'start', behavior: 'instant' })
    }
    scrollTarget.current = ''
  }, [loading, anchor, filtered, mobile])

  function turnPage(next) {
    const id = filtered[next * PAGE_SIZE].id
    scrollTarget.current = id
    setAnchor(id)
  }

  const hasFilters = Boolean(q) || src !== 'all' || cat !== 'all'
  // Category = profession — badalte hi localStorage me save ho jata hai.
  const pickCategory = (value) => {
    setAnchor('')
    setCat(value)
    saveProfession(value)
    setProfSet(true)
  }
  const clearFilters = () => {
    setQ('')
    setSrc('all')
    pickCategory('all')
  }

  const head = (
    <div className="sec-head jobs-head">
      <h1>Government jobs</h1>
      <p className="jobs-switch">
        Category filter me apna profession chunein (Software / IT bhi) — sirf
        wohi jobs dikhengi. ☆ star se save karein, <b>Saved</b> tab me milengi,
        ⏰ se reminder (email) set karein — <b>Reminders</b> tab me dekhein.
      </p>
    </div>
  )

  const tabs = (
    <div className="sub-tabs" role="tablist" aria-label="Jobs and saved jobs">
      <button
        type="button"
        role="tab"
        aria-selected={view === 'all'}
        className={`sub-tab${view === 'all' ? ' active' : ''}`}
        onClick={() => setView('all')}
      >
        📋 All jobs <span className="sub-tab-count">{profCount}</span>
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={view === 'saved'}
        className={`sub-tab${view === 'saved' ? ' active' : ''}`}
        onClick={() => { setView('saved'); setAnchor('') }}
      >
        ⭐ Saved <span className="sub-tab-count">{starredJobs.length}</span>
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={view === 'reminders'}
        className={`sub-tab${view === 'reminders' ? ' active' : ''}`}
        onClick={() => { setView('reminders'); setAnchor('') }}
      >
        ⏰ Reminders{' '}
        <span className="sub-tab-count">
          {reminders.items.filter((r) => r.status === 'pending').length}
        </span>
      </button>
    </div>
  )

  // Pehli baar: list dikhane se pehle profession set karna hoga.
  if (!profSet && !anchor) {
    return (
      <section className="jobs" id="jobs">
        <div className="wrap">
          {head}
          <ProfessionGate onPick={pickCategory} />
        </div>
      </section>
    )
  }

  // Saved view: sirf is panel se ★ ki gayi jobs.
  if (view === 'saved') {
    return (
      <section className="jobs" id="jobs">
        <div className="wrap">
          {head}
          {tabs}
          {loading ? (
            <div className="grid jobs-grid" aria-hidden="true">
              {[0, 1, 2].map((i) => <div className="card job-skeleton" key={i} />)}
            </div>
          ) : (
            <SavedJobs jobs={starredJobs} newIds={newIds} saved={saved} />
          )}
        </div>
      </section>
    )
  }

  // Reminders view: is panel (job) ke sare reminders — pending, sent, failed.
  if (view === 'reminders') {
    return (
      <section className="jobs" id="jobs">
        <div className="wrap">
          {head}
          {tabs}
          <RemindersList reminders={reminders} what="job" />
        </div>
      </section>
    )
  }

  return (
    <section className="jobs" id="jobs">
      <div className="wrap">
        {head}
        {tabs}

        {/* status bar: API state + last run + manual refresh */}
        <div className="feed-bar" role="status" aria-live="polite">
          <span className={`feed-dot ${error ? 'off' : 'on'}`} aria-hidden="true" />
          <span className="feed-state">
            {error
              ? 'Could not reach the jobs feed'
              : loading
                ? 'Connecting to agent…'
                : `Live · ${status?.jobs_total ?? jobs.length} jobs tracked`}
          </span>
          {status?.last_run && (
            <span className="feed-run">
              Last run {timeAgo(status.last_run.ran_at)} ·{' '}
              {status.last_run.sources_ok.length} sources ok
            </span>
          )}
          <button className="feed-refresh" onClick={refresh} disabled={refreshing} aria-label="Refresh feed">
            {refreshing ? 'Refreshing…' : '↻ Refresh'}
          </button>
          {notify.available && (
            <button
              className="feed-refresh"
              onClick={notify.subscribed ? notify.disable : notify.allow}
              disabled={notify.busy}
            >
              {notify.busy ? 'Updating alerts…' : notify.subscribed ? 'Turn off job alerts' : 'Enable job alerts'}
            </button>
          )}
          {refreshMessage && <span className="feed-feedback">{refreshMessage}</span>}
          {notify.error && <p className="feed-alert-error">{notify.error}</p>}
        </div>

        {/* FILTERS: search + source + category */}
        {jobs.length > 0 && (
          <div className="filter-bar" role="search">
            <input
              className="f-search"
              type="search"
              placeholder="Search title, contact, email…"
              value={q}
              onChange={(e) => { setAnchor(''); setQ(e.target.value) }}
              aria-label="Search jobs"
            />
            <select
              className="f-select"
              value={src}
              onChange={(e) => { setAnchor(''); setSrc(e.target.value) }}
              aria-label="Filter by source"
            >
              <option value="all">All sources</option>
              {sources.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
            <select
              className="f-select"
              value={cat}
              onChange={(e) => pickCategory(e.target.value)}
              aria-label="Filter by profession / category"
            >
              <option value="all">All jobs</option>
              {categories.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <span className="f-count" aria-live="polite">
              {filtered.length} of {jobs.length}
            </span>
            {hasFilters && (
              <button className="f-clear" onClick={clearFilters}>
                ✕ Clear
              </button>
            )}
          </div>
        )}

        {loading && (
          <div className="grid jobs-grid" aria-hidden="true">
            {[0, 1, 2].map((i) => (
              <div className="card job-skeleton" key={i} />
            ))}
          </div>
        )}

        {!loading && jobs.length === 0 && (
          <div className="feed-empty">
            {error ? (
              <>
                <b>Can't reach the agent.</b>
                <p>
                  <code>python api_server.py</code> chalayen — feed apne aap
                  reload ho jayega.
                </p>
              </>
            ) : (
              <>
                <b>Abhi koi job tracked nahi.</b>
                <p>
                  Agent ka pehla run karein (<code>python main.py</code>) — jobs
                  yahan live aa jayengi.
                </p>
              </>
            )}
          </div>
        )}

        {!loading && jobs.length > 0 && filtered.length === 0 && (
          <div className="feed-empty">
            <b>Koi job filters se match nahi hui.</b>
            <p>
              Search ya filters badlein —{' '}
              <button className="link-btn" onClick={clearFilters}>
                sab jobs dikhayein
              </button>
            </p>
          </div>
        )}

        {!loading && filtered.length > 0 && (
          <div ref={grid} id="jobs-list" className="grid jobs-grid" tabIndex={-1}>
            {visibleJobs.map((j) => (
              <article
                key={j.id}
                tabIndex={-1}
                id={`job-${j.id}`}
                className={`card job ${newIds.has(j.id) ? 'is-new' : ''}`}
              >
                <div className="job-top">
                  <span className="job-src">{j.source}</span>
                  {j.category && <span className="job-cat">{j.category}</span>}
                  {newIds.has(j.id) && (
                    <span className="job-new" aria-label="New">
                      NEW
                    </span>
                  )}
                  <div className="card-actions">
                    <StarButton on={saved.has(j.id)} onToggle={() => saved.toggle(j.id)} />
                    <RemindButton
                      kind="job"
                      item={{ id: j.id, title: j.title, url: j.url }}
                      hasPending={remindedIds.has(String(j.id))}
                      busy={reminders.busy}
                      onCreate={reminders.create}
                    />
                  </div>
                </div>
                <h3>
                  {j.url ? (
                    <a href={j.url} target="_blank" rel="noreferrer noopener">
                      {j.title}
                    </a>
                  ) : (
                    j.title
                  )}
                </h3>
                <div className="job-meta">
                  {j.posted_date && (
                    <span>Posted {fmtDate(j.posted_date)}</span>
                  )}
                  {j.last_date && (
                    <span className="job-deadline">
                      Apply by {fmtDate(j.last_date)}
                    </span>
                  )}
                  {j.first_seen && (
                    <span className="job-seen">{timeAgo(j.first_seen)}</span>
                  )}
                </div>
                {j.quota_note && (
                  <span className={j.quota_note === 'Balochistan eligible' ? 'job-quota confirmed' : 'job-quota'}>
                    {j.quota_note}
                  </span>
                )}
                {(j.contact_person || j.contact_phone || j.contact_email) && (
                  <div className="job-contact" aria-label="Apply info">
                    {j.contact_person && (
                      <span className="jc-person">👤 {j.contact_person}</span>
                    )}
                    {j.contact_phone && (
                      <a className="jc-phone" href={telHref(j.contact_phone)}>
                        ☎ {j.contact_phone}
                      </a>
                    )}
                    {j.contact_email && (
                      <a className="jc-mail" href={`mailto:${j.contact_email}`}>
                        ✉ {j.contact_email}
                      </a>
                    )}
                  </div>
                )}
                {j.url && (
                  <a
                    className="job-apply"
                    href={j.url}
                    target="_blank"
                    rel="noreferrer noopener"
                  >
                    View posting ↗
                  </a>
                )}
              </article>
            ))}
          </div>
        )}
        {mobile && filtered.length > PAGE_SIZE && (
          <div className="job-pages" role="group" aria-label="Job pages">
            <button className="feed-refresh" aria-controls="jobs-list" disabled={page === 0}
              onClick={() => turnPage(page - 1)}>Previous</button>
            <span aria-live="polite">{start + 1}–{start + visibleJobs.length} of {filtered.length}</span>
            <button className="feed-refresh" aria-controls="jobs-list" disabled={start + PAGE_SIZE >= filtered.length}
              onClick={() => turnPage(page + 1)}>Next</button>
          </div>
        )}
      </div>
    </section>
  )
}
