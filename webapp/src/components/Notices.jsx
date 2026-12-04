import { useEffect, useMemo, useState } from 'react'
import { getProfession, saveProfession, noticeMatchesProfession, PROFESSIONS } from '../lib/profession'
import { useSaved } from '../hooks/useSaved'
import { useReminders } from '../hooks/useReminders'
import ProfessionGate from './ProfessionGate'
import RemindersList from './RemindersList'
import RemindButton from './RemindButton'
import StarButton from './StarButton'

const MOBILE_WIDTH = '(max-width: 768px)'
const PAGE_SIZE = 12
const SECTION_ORDER = ['Tenders', 'EOI', 'RFP', 'PreQualification']
const seenFormat = new Intl.DateTimeFormat(undefined, {
  day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
})

const timeAgo = (iso) => {
  if (!iso) return ''
  const mins = Math.max(0, (Date.now() - new Date(iso).getTime()) / 60000)
  if (Number.isNaN(mins)) return ''
  if (mins < 1) return 'just now'
  if (mins < 60) return `${Math.floor(mins)}m ago`
  if (mins < 1440) return `${Math.floor(mins / 60)}h ago`
  return `${Math.floor(mins / 1440)}d ago`
}

const fmtSeen = (iso) => {
  if (!iso) return ''
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? String(iso).slice(0, 16) : seenFormat.format(d)
}

const TYPE_GUIDE = {
  'Bidding Document': {
    image: '/notices/bidding-document.svg',
    what: 'Full bid document',
    detail: 'Scope of work, eligibility, terms & conditions and how to submit the bid.',
  },
  'NIT Document': {
    image: '/notices/nit-document.svg',
    what: 'Public NIT / advertisement',
    detail: 'Newspaper notice with tender dates, fee, contact and submission details.',
  },
  'BOQ Document': {
    image: '/notices/boq-document.svg',
    what: 'Bill of Quantities',
    detail: 'Item-wise work quantities and rate schedule used to price the bid.',
  },
  Attendance: {
    image: '/notices/attendance.svg',
    what: 'Site visit / attendance sheet',
    detail: 'Mandatory pre-bid site visit record or attendance requirement.',
  },
}

const TYPE_FALLBACK = {
  image: '',
  what: 'Notice document',
  detail: 'Official document attached to this notice.',
}

const typeGuide = (type) => TYPE_GUIDE[type] || TYPE_FALLBACK

const SECTION_GUIDE = {
  Tenders: {
    what: 'Open bidding',
    detail: 'Works, goods and services offered for open competitive bidding.',
  },
  EOI: {
    what: 'Expression of Interest',
    detail: 'Firms and consultants invited to register interest before formal bidding.',
  },
  RFP: {
    what: 'Request for Proposals',
    detail: 'Consulting or technical proposals invited, with scope and evaluation terms.',
  },
  PreQualification: {
    what: 'Pre-qualification',
    detail: 'Contractors and firms screened for eligibility before the tender stage.',
  },
}

const sectionGuide = (section) => SECTION_GUIDE[section] || {
  what: 'Notice',
  detail: 'Official BPPRA notice.',
}

export default function Notices({ feed }) {
  const { posts, meta, error, loading, refreshing, refreshMessage, refresh } = feed
  const [view, setView] = useState('notices')
  const [prof, setProf] = useState(() => getProfession())
  const saved = useSaved('notices')
  const reminders = useReminders('notice')
  const [q, setQ] = useState('')
  const [section, setSection] = useState('all')
  const [docType, setDocType] = useState('all')
  const [dateWindow, setDateWindow] = useState('all')
  const [page, setPage] = useState(0)
  const [mobile, setMobile] = useState(() => window.matchMedia(MOBILE_WIDTH).matches)

  useEffect(() => {
    const media = window.matchMedia(MOBILE_WIDTH)
    const resize = () => setMobile(media.matches)
    media.addEventListener('change', resize)
    return () => media.removeEventListener('change', resize)
  }, [])

  const sections = useMemo(() => {
    const present = new Set(posts.map((p) => p.section).filter(Boolean))
    return SECTION_ORDER.filter((s) => present.has(s))
  }, [posts])

  const types = useMemo(() => {
    const found = new Set()
    posts.forEach((p) => (p.types || p.links || []).forEach((t) => {
      const name = typeof t === 'string' ? t : t.type
      if (name) found.add(name)
    }))
    return [...found].sort()
  }, [posts])

  // Profession ke mutabiq notices ka total
  const profCount = useMemo(
    () => posts.filter((p) => noticeMatchesProfession(p, prof)).length,
    [posts, prof]
  )

  // Sirf is panel se ★ ki gayi notices (profession se independent)
  const starredPosts = useMemo(
    () => posts.filter((p) => saved.ids.has(String(p.id))),
    [posts, saved.ids]
  )

  // Jis notice par abhi pending reminder hai — ⏰ highlighted.
  const remindedIds = useMemo(
    () => new Set(
      reminders.items
        .filter((r) => r.status === 'pending' || r.status === 'sending')
        .map((r) => r.item_id)
    ),
    [reminders.items]
  )

  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase()
    const cutoff = dateWindow === 'all' ? 0 : Date.now() - Number(dateWindow) * 86400000
    return posts.filter((p) => {
      if (!noticeMatchesProfession(p, prof)) return false
      if (section !== 'all' && p.section !== section) return false
      if (docType !== 'all' && !(p.types || []).includes(docType)) return false
      if (cutoff) {
        const seen = new Date(p.first_seen).getTime()
        if (!Number.isFinite(seen) || seen < cutoff) return false
      }
      if (!term) return true
      return [p.title, p.ref_no, p.department, p.section, ...(p.types || []),
        ...(p.links || []).map((l) => l.url)].join(' ').toLowerCase().includes(term)
    })
  }, [posts, q, section, docType, dateWindow, prof])

  const start = mobile ? page * PAGE_SIZE : 0
  const visible = mobile ? filtered.slice(start, start + PAGE_SIZE) : filtered
  const hasFilters = Boolean(q) || section !== 'all' || docType !== 'all'
    || dateWindow !== 'all' || (prof !== null && prof !== 'all')

  const pickProfession = (value) => {
    saveProfession(value)
    setProf(value)
    setPage(0)
    setView('notices')
  }

  const clearFilters = () => {
    setQ('')
    setSection('all')
    setDocType('all')
    setDateWindow('all')
    saveProfession('all')
    setProf('all')
    setPage(0)
  }

  const withFilter = (fn) => (event) => { setPage(0); fn(event.target.value) }

  // Notice card — dono views (list aur Saved) isi ko use karte hain.
  const renderNotice = (p) => {
    const allLinks = p.links || []
    const shownLinks = docType === 'all'
      ? allLinks
      : allLinks.filter((link) => link.type === docType)
    const primary = shownLinks[0]?.url || p.url
    const sectionInfo = sectionGuide(p.section)

    return (
      <article key={p.id} id={`notice-${p.id}`} className="card job notice">
        <div className="job-top">
          <span className="job-src" title={`${sectionInfo.what} — ${sectionInfo.detail}`}>
            {p.section}
          </span>
          {p.ref_no && <span className="notice-ref">{p.ref_no}</span>}
          {p.first_seen && Date.now() - new Date(p.first_seen).getTime() < 86400000 && (
            <span className="job-new" aria-label="New">NEW</span>
          )}
          <div className="card-actions">
            <StarButton
              on={saved.has(p.id)}
              onToggle={() => saved.toggle(p.id)}
              label="notice"
            />
            <RemindButton
              kind="notice"
              item={{ id: p.id, title: p.title, url: primary }}
              hasPending={remindedIds.has(String(p.id))}
              busy={reminders.busy}
              onCreate={reminders.create}
            />
          </div>
        </div>

        <h3>
          {primary ? (
            <a href={primary} target="_blank" rel="noreferrer noopener">{p.title}</a>
          ) : p.title}
        </h3>

        <div className="job-meta notice-meta">
          {p.department && <span>{p.department}</span>}
          {p.first_seen && <span>First seen {fmtSeen(p.first_seen)}</span>}
        </div>

        <div className="notice-links" aria-label="Direct document links">
          {shownLinks.map((link, i) => {
            const guide = typeGuide(link.type)
            return (
              <div className="notice-link" key={`${link.url}-${i}`}>
                {guide.image && (
                  <img src={guide.image} alt="" loading="lazy" />
                )}
                <div className="notice-link-body">
                  <a href={link.url} target="_blank" rel="noreferrer noopener">
                    {link.type} ↗
                  </a>
                  <span className="notice-what">{guide.what}</span>
                  <span className="notice-detail">{guide.detail}</span>
                  <span className="notice-url">{link.url}</span>
                </div>
              </div>
            )
          })}
        </div>

        {primary && (
          <a className="job-apply" href={primary} target="_blank" rel="noreferrer noopener">
            View posting ↗
          </a>
        )}
      </article>
    )
  }

  const head = (
    <div className="sec-head jobs-head notices-head">
      <h1>
        {view === 'saved' ? 'Saved notices'
          : view === 'reminders' ? 'Notice reminders' : 'BPPRA tenders & notices'}
      </h1>
      <p>
        {view === 'saved'
          ? 'Sirf Notices panel se ★ ki gayi tenders & notices — doosri panel ki save yahan nahi aayegi.'
          : view === 'reminders'
            ? '⏰ se set kiye gaye reminders — due par Gmail email (ya desktop popup) par yaad aayega.'
            : 'Direct posting and document URLs from the new BPPRA site — filter before you open.'}
      </p>
    </div>
  )

  const tabs = (
    <div className="sub-tabs" role="tablist" aria-label="Notices and saved notices">
      <button
        type="button"
        role="tab"
        aria-selected={view === 'notices'}
        className={`sub-tab${view === 'notices' ? ' active' : ''}`}
        onClick={() => { setView('notices'); setPage(0) }}
      >
        📑 Notices <span className="sub-tab-count">{profCount}</span>
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={view === 'saved'}
        className={`sub-tab${view === 'saved' ? ' active' : ''}`}
        onClick={() => { setView('saved'); setPage(0) }}
      >
        ⭐ Saved <span className="sub-tab-count">{starredPosts.length}</span>
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={view === 'reminders'}
        className={`sub-tab${view === 'reminders' ? ' active' : ''}`}
        onClick={() => { setView('reminders'); setPage(0) }}
      >
        ⏰ Reminders{' '}
        <span className="sub-tab-count">
          {reminders.items.filter((r) => r.status === 'pending').length}
        </span>
      </button>
    </div>
  )

  // Pehli baar: notices dikhane se pehle profession set karna hoga.
  if (prof === null) {
    return (
      <section className="jobs notices" id="notices">
        <div className="wrap">
          {head}
          <ProfessionGate
            onPick={pickProfession}
            heading="Profession chunein — notices bhi usi ke mutabiq"
          />
        </div>
      </section>
    )
  }

  // Reminders view: is panel (notice) ke sare reminders.
  if (view === 'reminders') {
    return (
      <section className="jobs notices" id="notices">
        <div className="wrap">
          {head}
          {tabs}
          <RemindersList reminders={reminders} what="notice" />
        </div>
      </section>
    )
  }

  // Saved view: sirf is panel se ★ ki gayi notices.
  if (view === 'saved') {
    const savedStart = mobile ? page * PAGE_SIZE : 0
    const savedVisible = mobile
      ? starredPosts.slice(savedStart, savedStart + PAGE_SIZE)
      : starredPosts
    return (
      <section className="jobs notices" id="notices">
        <div className="wrap">
          {head}
          {tabs}
          {loading && (
            <div className="grid jobs-grid" aria-hidden="true">
              {[0, 1, 2].map((i) => <div className="card job-skeleton" key={i} />)}
            </div>
          )}
          {!loading && starredPosts.length === 0 && (
            <div className="feed-empty">
              <b>Abhi koi notice save nahi.</b>
              <p>
                Notices list me card ke upar <b>☆</b> dabayein — wahi notice yahan
                <b> Saved</b> me aa jayegi.
              </p>
            </div>
          )}
          {!loading && starredPosts.length > 0 && (
            <div className="grid jobs-grid">
              {savedVisible.map((p) => renderNotice(p))}
            </div>
          )}
          {mobile && starredPosts.length > PAGE_SIZE && (
            <div className="job-pages" role="group" aria-label="Saved notice pages">
              <button className="feed-refresh" disabled={page === 0}
                onClick={() => setPage(page - 1)}>Previous</button>
              <span aria-live="polite">
                {savedStart + 1}–{savedStart + savedVisible.length} of {starredPosts.length}
              </span>
              <button className="feed-refresh"
                disabled={savedStart + PAGE_SIZE >= starredPosts.length}
                onClick={() => setPage(page + 1)}>Next</button>
            </div>
          )}
        </div>
      </section>
    )
  }

  return (
    <section className="jobs notices" id="notices">
      <div className="wrap">
        {head}
        {tabs}

        {sections.length > 0 && (
          <div className="notice-guide" aria-label="What each section means">
            {sections.map((name) => {
              const guide = sectionGuide(name)
              return (
                <div className="notice-guide-item" key={name}>
                  <span className="notice-guide-name">{name}</span>
                  <span className="notice-guide-what">{guide.what}</span>
                  <span className="notice-guide-detail">{guide.detail}</span>
                </div>
              )
            })}
          </div>
        )}

        <div className="feed-bar" role="status" aria-live="polite">
          <span className={`feed-dot ${error ? 'off' : 'on'}`} aria-hidden="true" />
          <span className="feed-state">
            {error
              ? 'Could not reach the agent'
              : loading
                ? 'Connecting to agent…'
                : `Live · ${meta?.total ?? posts.length} notices tracked`}
          </span>
          {meta?.generatedAt && (
            <span className="feed-run">
              Updated {timeAgo(meta.generatedAt)}
              {meta.sectionsFailed?.length ? ` · cached: ${meta.sectionsFailed.join(', ')}` : ''}
            </span>
          )}
          <button className="feed-refresh" onClick={refresh} disabled={refreshing}>
            {refreshing ? 'Refreshing…' : '↻ Refresh'}
          </button>
          {refreshMessage && <span className="feed-feedback">{refreshMessage}</span>}
        </div>

        {posts.length > 0 && (
          <div className="filter-bar" role="search">
            <input
              className="f-search"
              type="search"
              placeholder="Search title, reference, department, URL…"
              value={q}
              onChange={withFilter(setQ)}
              aria-label="Search notices"
            />
            <select
              className="f-select"
              value={prof ?? 'all'}
              onChange={(e) => pickProfession(e.target.value)}
              aria-label="Filter by profession"
            >
              <option value="all">All jobs</option>
              {PROFESSIONS.map((name) => (
                <option key={name} value={name}>{name}</option>
              ))}
            </select>
            <select className="f-select" value={section} onChange={withFilter(setSection)}
              aria-label="Filter by section">
              <option value="all">All sections</option>
              {sections.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
            <select className="f-select" value={docType} onChange={withFilter(setDocType)}
              aria-label="Filter by document type">
              <option value="all">All document types</option>
              {types.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
            <select className="f-select" value={dateWindow} onChange={withFilter(setDateWindow)}
              aria-label="Filter by first-seen date">
              <option value="all">Any date</option>
              <option value="7">Last 7 days</option>
              <option value="30">Last 30 days</option>
              <option value="90">Last 90 days</option>
            </select>
            <span className="f-count" aria-live="polite">
              {filtered.length} of {posts.length}
            </span>
            {hasFilters && (
              <button className="f-clear" onClick={clearFilters}>✕ Clear</button>
            )}
          </div>
        )}

        {posts.length > 0 && types.length > 0 && (
          <div className="notice-legend" aria-label="Document type guide">
            <span className="notice-legend-title">Link guide</span>
            {types.map((type) => {
              const guide = typeGuide(type)
              return (
                <span className="notice-legend-item" key={type}>
                  {guide.image && <img src={guide.image} alt="" loading="lazy" />}
                  <span className="notice-legend-body">
                    <b>{type}</b>
                    <span>{guide.what} — {guide.detail}</span>
                  </span>
                </span>
              )
            })}
          </div>
        )}

        {loading && (
          <div className="grid jobs-grid" aria-hidden="true">
            {[0, 1, 2].map((i) => <div className="card job-skeleton" key={i} />)}
          </div>
        )}

        {!loading && posts.length === 0 && (
          <div className="feed-empty">
            {error ? (
              <>
                <b>Can't reach the agent.</b>
                <p><code>python api_server.py</code> chalayen — feed apne aap reload ho jayega.</p>
              </>
            ) : (
              <>
                <b>Abhi koi notice tracked nahi.</b>
                <p>
                  Pehle ek scrape karein: <code>python main.py --notices</code>{' '}
                  ya regular agent run.
                </p>
              </>
            )}
          </div>
        )}

        {!loading && posts.length > 0 && filtered.length === 0 && (
          <div className="feed-empty">
            <b>Koi notice filters se match nahi hui.</b>
            <p>
              Search ya filters badlein —{' '}
              <button className="link-btn" onClick={clearFilters}>sab notices dikhayein</button>
            </p>
          </div>
        )}

        {!loading && visible.length > 0 && (
          <div className="grid jobs-grid">
            {visible.map((p) => renderNotice(p))}
          </div>
        )}

        {mobile && filtered.length > PAGE_SIZE && (
          <div className="job-pages" role="group" aria-label="Notice pages">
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
