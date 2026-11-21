import { createContext, useCallback, useContext, useEffect, useId, useRef, useState } from "react"

export function Avatar({ person, size = 36 }) {
  const initials = (person?.name || "?")
    .split(" ")
    .map((part) => part[0])
    .slice(0, 2)
    .join("")
    .toUpperCase()
  return (
    <span className="avatar" style={{ "--size": `${size}px` }} aria-hidden="true">
      {person?.avatar ? <img src={person.avatar} alt="" width={size} height={size} loading="lazy" /> : initials}
    </span>
  )
}

export function Progress({ percent, large = false, label }) {
  const width = Math.min(100, Math.max(0, percent))
  return (
    <div
      className={`progress ${large ? "progress-lg" : ""} ${percent >= 100 ? "is-funded" : ""}`}
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(width)}
      aria-label={label || `${Math.round(percent)}% funded`}
    >
      <div className="progress-fill" style={{ width: `${width}%` }} />
    </div>
  )
}

/** Label, control, help text and error wired together for screen readers. */
export function Field({ label, help, error, optional, children }) {
  const id = useId()
  const helpId = help ? `${id}-help` : undefined
  const errorId = error ? `${id}-error` : undefined
  const describedBy = [helpId, errorId].filter(Boolean).join(" ") || undefined
  return (
    <div className={`field ${error ? "has-error" : ""}`}>
      <label htmlFor={id}>
        {label} {optional && <span className="optional">(optional)</span>}
      </label>
      {children({ id, "aria-describedby": describedBy, "aria-invalid": error ? true : undefined })}
      {help && (
        <p id={helpId} className="help">
          {help}
        </p>
      )}
      {error && (
        <p id={errorId} className="field-error">
          {error}
        </p>
      )}
    </div>
  )
}

export function FormError({ error }) {
  if (!error) return null
  return (
    <div className="form-error" role="alert">
      {error}
    </div>
  )
}

export function Empty({ title, children, action }) {
  return (
    <div className="empty">
      <h2 className="h3">{title}</h2>
      {children && <p>{children}</p>}
      {action}
    </div>
  )
}

export function CardSkeletons({ count = 4 }) {
  return (
    <div className="grid" aria-hidden="true">
      {Array.from({ length: count }, (_, i) => (
        <div key={i}>
          <div className="skeleton" style={{ aspectRatio: "4 / 3" }} />
          <div className="skeleton" style={{ height: 18, marginTop: 14, width: "80%" }} />
          <div className="skeleton" style={{ height: 14, marginTop: 10, width: "60%" }} />
        </div>
      ))}
    </div>
  )
}

/** Native <dialog>: focus trap, Escape to close and focus return come built in. */
export function Dialog({ open, onClose, title, children, labelId }) {
  const ref = useRef(null)
  const fallbackId = useId()
  const headingId = labelId || fallbackId
  useEffect(() => {
    const el = ref.current
    if (!el) return
    if (open && !el.open) el.showModal?.()
    if (!open && el.open) el.close()
  }, [open])
  return (
    // eslint-disable-next-line jsx-a11y/no-noninteractive-element-interactions, jsx-a11y/click-events-have-key-events
    <dialog
      ref={ref}
      className="dialog"
      aria-labelledby={headingId}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
    >
      {open && (
        <div className="dialog-body">
          <div className="dialog-head">
            <h2 id={headingId} className="h2">
              {title}
            </h2>
            <button type="button" className="close" onClick={onClose} aria-label="Close">
              ×
            </button>
          </div>
          {children}
        </div>
      )}
    </dialog>
  )
}

const ToastContext = createContext(() => {})

export function ToastProvider({ children }) {
  const [message, setMessage] = useState(null)
  const timer = useRef(null)
  const show = useCallback((text) => {
    setMessage(text)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setMessage(null), 3500)
  }, [])
  return (
    <ToastContext.Provider value={show}>
      {children}
      <div aria-live="polite" className="sr-only-live">
        {message && <div className="toast">{message}</div>}
      </div>
    </ToastContext.Provider>
  )
}

export const useToast = () => useContext(ToastContext)

export function useTitle(title) {
  useEffect(() => {
    document.title = title ? `${title} | Ezwa` : "Ezwa | Crowdfunding for causes across Egypt"
  }, [title])
}
