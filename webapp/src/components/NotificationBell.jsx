import { useEffect, useRef, useState } from 'react'
import { API } from '../hooks/useJobs'

const READ_KEY = 'hireloom-inbox-read-through'

function readThrough() {
  try {
    const cursor = Number(localStorage.getItem(READ_KEY))
    return Number.isSafeInteger(cursor) && cursor > 0 ? cursor : 0
  } catch { return 0 }
}

function PostingLink({ job }) {
  if (!/^https?:\/\//i.test(job.url || '')) return <span>{job.title}</span>
  return <a href={job.url} target="_blank" rel="noopener noreferrer">{job.title} ↗</a>
}

export default function NotificationBell() {
  const [open, setOpen] = useState(false)
  const buttonRef = useRef(null)
  const panelRef = useRef(null)
  const [before, setBefore] = useState(null)
  const [page, setPage] = useState(null)
  const [read, setRead] = useState(readThrough)
  const [attempt, setAttempt] = useState(0)
  const [error, setError] = useState('')
  const unread = page?.readThrough === read ? page.unreadCount : 0
  const current = page?.before === before ? page : null

  useEffect(() => {
    const sync = (event) => {
      if (event.key === READ_KEY || event.key === null) setRead(readThrough())
    }
    window.addEventListener('storage', sync)
    return () => window.removeEventListener('storage', sync)
  }, [])

  useEffect(() => {
    let disposed = false
    let request = null
    const update = async () => {
      if (request) return
      request = new AbortController()
      const timeout = setTimeout(() => request.abort(), 12000)
      try {
        const query = new URLSearchParams({ read_through: String(read) })
        if (before !== null) query.set('before', String(before))
        const response = await fetch(API + '/notifications?' + query, { signal: request.signal, cache: 'no-store' })
        if (!response.ok) throw new Error()
        const data = await response.json()
        if (disposed) return
        setPage({ before, alerts: data.alerts, next: data.next_before,
          readThrough: read, unreadCount: data.unread_count, latestUnreadId: data.latest_unread_id })
        setError('')
      } catch {
        if (!disposed) setError('Could not update notifications.')
      } finally {
        clearTimeout(timeout)
        request = null
      }
    }
    const checkVisible = () => { if (!document.hidden) update() }
    setError('')
    update()
    const timer = setInterval(checkVisible, 30000)
    document.addEventListener('visibilitychange', checkVisible)
    window.addEventListener('hireloom:feed-refreshed', update)
    return () => {
      disposed = true
      clearInterval(timer)
      document.removeEventListener('visibilitychange', checkVisible)
      window.removeEventListener('hireloom:feed-refreshed', update)
      request?.abort()
    }
  }, [before, attempt, read])

  useEffect(() => {
    if (!open) return
    const close = () => {
      setOpen(false)
      setBefore(null)
    }
    const onPointerDown = (event) => {
      if (!panelRef.current?.contains(event.target) && !buttonRef.current?.contains(event.target)) close()
    }
    const onKeyDown = (event) => {
      if (event.key === 'Escape') {
        close()
        buttonRef.current?.focus()
      }
    }
    document.addEventListener('pointerdown', onPointerDown, true)
    document.addEventListener('keydown', onKeyDown)
    window.addEventListener('pagehide', close)
    return () => {
      document.removeEventListener('pointerdown', onPointerDown, true)
      document.removeEventListener('keydown', onKeyDown)
      window.removeEventListener('pagehide', close)
    }
  }, [open])

  function toggleInbox() {
    if (open) setBefore(null)
    else setAttempt((n) => n + 1)
    setOpen(!open)
  }

  function markRead() {
    const cursor = Math.max(page.latestUnreadId, read, readThrough())
    setRead(cursor)
    try { localStorage.setItem(READ_KEY, String(cursor)) } catch {}
  }

  return (
    <>
      <button ref={buttonRef} className="bell-button" type="button" onClick={toggleInbox}
        aria-expanded={open} aria-controls="job-inbox"
        aria-label={unread ? `Job notifications, ${unread} unread ${unread === 1 ? 'alert' : 'alerts'}` : 'Job notifications'} title="Job notifications">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9Z" />
          <path d="M10 20a2.2 2.2 0 0 0 4 0" />
        </svg>
        {unread > 0 && <span className="bell-count" aria-hidden="true">{unread}</span>}
      </button>
      <section ref={panelRef} id="job-inbox" className="job-inbox" hidden={!open} aria-labelledby="inbox-heading">
        <div className="inbox-head">
          <h2 id="inbox-heading">Job notifications</h2>
          {unread > 0 && <button type="button" onClick={markRead}>Mark all read</button>}
        </div>
        {error && <p role="status">{error} <button onClick={() => setAttempt((n) => n + 1)}>Retry</button></p>}
        {!current && !error && <p role="status">Loading notifications…</p>}
        {current?.alerts.length === 0 && !error && <p>No job alerts yet. New jobs will appear here when the tracker finds them.</p>}
        {current?.alerts.length > 0 && (
          <ul className="inbox-list">
            {current.alerts.map((alert) => (
              <li key={alert.id}>
                <div className="inbox-meta">
                  {alert.id > read && <strong>Unread</strong>}
                  <time dateTime={alert.created_at}>{new Date(alert.created_at).toLocaleString()}</time>
                </div>
                <h3>{alert.jobs.length === 1 ? <PostingLink job={alert.jobs[0]} /> : alert.title}</h3>
                <p>{alert.body}</p>
                {alert.jobs.length > 1 && (
                  <details><summary>View {alert.jobs.length} jobs</summary>
                    <ul>{alert.jobs.map((job, index) => <li key={index}><PostingLink job={job} /> · {job.quota_note}</li>)}</ul>
                  </details>
                )}
              </li>
            ))}
          </ul>
        )}
        <div className="inbox-foot">
          <a href="/jobs/">Browse jobs</a>
          {before !== null && <button onClick={() => setBefore(null)}>Latest alerts</button>}
          {current?.next && <button onClick={() => setBefore(current.next)}>Older alerts</button>}
        </div>
      </section>
    </>
  )
}
