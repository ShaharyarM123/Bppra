import { useTheme } from '../hooks/useTheme'

/**
 * Neumorphic light/dark switch (reference: pill 2.64:1 soft-UI toggle).
 * - Saari dimensions styles.css me `--size` se calc hoti hain
 *   (header context me 56px) → desktop aur mobile par IDENTICAL shape.
 * - role=switch + aria-checked + native <button> (Space/Enter free).
 * - State html[data-theme] se aati hai; persistence + OS preference
 *   useTheme hook sambhalta hai (yc-theme key).
 */
export default function ThemeToggle() {
  const { theme, toggle } = useTheme()

  return (
    <button
      type="button"
      className="nt-toggle"
      role="switch"
      aria-checked={theme === 'dark'}
      aria-label="Toggle dark mode"
      onClick={toggle}
    >
      <span className="nt-thumb" aria-hidden="true">
        {/* sun: circle + 8 thin rays */}
        <svg
          className="nt-icon nt-sun"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
        >
          <circle cx="12" cy="12" r="4.2" />
          <path d="M12 2V5M12 19V22M2 12H5M19 12H22M4.93 4.93L7.05 7.05M19.07 4.93L16.95 7.05M4.93 19.07L7.05 16.95M19.07 19.07L16.95 16.95" />
        </svg>
        {/* crescent moon + 2 sparkle stars */}
        <svg className="nt-icon nt-moon" viewBox="0 0 24 24" fill="currentColor">
          <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79Z" />
          <path d="M20.2 1.6L20.95 3.45L22.8 4.2L20.95 4.95L20.2 6.8L19.45 4.95L17.6 4.2L19.45 3.45Z" />
          <path d="M22.2 8.4L22.6 9.4L23.6 9.8L22.6 10.2L22.2 11.2L21.8 10.2L20.8 9.8L21.8 9.4Z" />
        </svg>
      </span>
      <span className="nt-label nt-label--light" aria-hidden="true">
        <span>Light</span>
        <span>Mode</span>
      </span>
      <span className="nt-label nt-label--dark" aria-hidden="true">
        <span>Dark</span>
        <span>Mode</span>
      </span>
    </button>
  )
}
