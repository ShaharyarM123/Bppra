import { PROFESSIONS, PROFESSION_META } from '../lib/profession'

// Pehli baar user ko list dikhane se pehle profession chunna hota hai —
// uske baad sirf usi profession ki jobs/notices dikhti hain.
export default function ProfessionGate({ onPick, heading = 'Apna profession chunein' }) {
  return (
    <div className="prof-gate" role="group" aria-label={heading}>
      <div className="prof-gate-head">
        <span className="prof-gate-emoji" aria-hidden="true">🎯</span>
        <div>
          <h2>{heading}</h2>
          <p>
            Agent sirf aapki profession ki jobs & notices dikhayega — pehle apna
            profession chunein. Baad me <b>All jobs</b> par badal kar sari
            categories dekh sakte hain.
          </p>
        </div>
      </div>

      <div className="prof-grid">
        {PROFESSIONS.map((name) => {
          const meta = PROFESSION_META[name]
          return (
            <button key={name} type="button" className="prof-card" onClick={() => onPick(name)}>
              <span className="prof-emoji" aria-hidden="true">{meta.emoji}</span>
              <b>{name}</b>
              <span className="prof-blurb">{meta.blurb}</span>
            </button>
          )
        })}
        <button type="button" className="prof-card all" onClick={() => onPick('all')}>
          <span className="prof-emoji" aria-hidden="true">✨</span>
          <b>All jobs</b>
          <span className="prof-blurb">Sari categories — kuch bhi nahi chupao</span>
        </button>
      </div>
    </div>
  )
}
