import { useState, useRef } from 'react'
import { useReveal } from '../hooks/useReveal'

const INFO = [
  { ico: '📍', label: 'Office', value: '123 Innovation Ave, Tech City' },
  { ico: '📞', label: 'Phone', value: '+92 300 0000000' },
  { ico: '✉️', label: 'Email', value: 'hello@hireloom.com' },
]

export default function Contact() {
  const [ref, inView] = useReveal()
  const [sent, setSent] = useState('')
  const timer = useRef(null)

  const onSubmit = (e) => {
    e.preventDefault()
    const form = e.currentTarget
    setSent('✅ Message ready — connecting you shortly!')
    form.reset()
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setSent(''), 4000)
  }

  return (
    <section className="contact" id="contact">
      <div className="wrap">
        <div className={`sec-head reveal ${inView ? 'in' : ''}`} ref={ref}>
          <span className="tag">Get in touch</span>
          <h2>Missing a source? Tell us</h2>
          <p>Know a job portal we don't track yet — we usually add it within a week.</p>
        </div>

        <div className="contact-grid">
          <div className="info-list">
            {INFO.map((it, i) => (
              <div
                key={it.label}
                className={`info reveal-left ${inView ? 'in' : ''}`}
                style={{ '--d': `${i * 110}ms` }}
              >
                <div className="ico" aria-hidden="true">{it.ico}</div>
                <div>
                  <b>{it.label}</b>
                  <span>{it.value}</span>
                </div>
              </div>
            ))}
          </div>

          <form className={`reveal-right ${inView ? 'in' : ''}`} style={{ '--d': '150ms' }} onSubmit={onSubmit}>
            <div className="f-row">
              <div>
                <label htmlFor="name">Name</label>
                <input id="name" name="name" type="text" placeholder="Your name" required autoComplete="name" />
              </div>
              <div>
                <label htmlFor="email">Email</label>
                <input id="email" name="email" type="email" placeholder="you@example.com" required autoComplete="email" />
              </div>
            </div>
            <div>
              <label htmlFor="message">Message</label>
              <textarea id="message" name="message" placeholder="Which portal should we scrape next? What jobs are you hunting?" required />
            </div>
            <button className="cta primary" type="submit" style={{ justifyContent: 'center' }}>
              Send Message →
            </button>
            <div className="form-msg" role="status" aria-live="polite">
              {sent}
            </div>
          </form>
        </div>
      </div>
    </section>
  )
}
