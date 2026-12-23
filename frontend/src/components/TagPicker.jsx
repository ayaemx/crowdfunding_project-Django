import { useId, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { api } from "../lib/api.js"

const MAX = 5
const VALID = /^[\p{L}\p{N}_\- ]{2,30}$/u // same rule as the API
const clean = (text) => text.toLowerCase().trim().replace(/\s+/g, " ")

/** Choose from tags other campaigns use, or create a new one. */
export default function TagPicker({ value, onChange }) {
  const id = useId()
  const [text, setText] = useState("")
  const [error, setError] = useState(null)
  const typed = clean(text)
  const full = value.length >= MAX
  const { data = [] } = useQuery({
    queryKey: ["tags", typed],
    queryFn: () => api(`/tags/${typed ? `?q=${encodeURIComponent(typed)}` : ""}`),
    placeholderData: (previous) => previous,
  })
  const options = data.map((t) => t.name).filter((name) => name !== "demo" && !value.includes(name) && name.includes(typed)).slice(0, 12)
  const isNew = typed.length > 1 && !value.includes(typed) && !data.some((t) => t.name === typed)

  function add(name) {
    const tag = clean(name)
    if (!tag) return
    if (!VALID.test(tag)) return setError("Use 2 to 30 letters, numbers, spaces or hyphens.")
    if (!value.includes(tag) && !full) onChange([...value, tag])
    setText("")
    setError(null)
  }
  // Keeps the text box focused, so choosing a tag never counts as leaving the box.
  const keepFocus = (e) => e.preventDefault()

  return (
    <div className={`field ${error ? "has-error" : ""}`}>
      <label htmlFor={id}>
        Tags <span className="optional">(optional)</span>
      </label>
      {value.length > 0 && (
        <ul className="tag-chosen" aria-label="Chosen tags">
          {value.map((tag) => (
            <li key={tag}>
              {tag}
              <button type="button" aria-label={`Remove ${tag}`} onClick={() => onChange(value.filter((t) => t !== tag))}>
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
      {!full && (
        <>
          <input
            id={id}
            className="input"
            value={text}
            maxLength={30}
            autoComplete="off"
            placeholder="Search tags or type a new one"
            aria-describedby={`${id}-help`}
            onChange={(e) => {
              setText(e.target.value)
              setError(null)
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === ",") {
                e.preventDefault()
                add(text)
              } else if (e.key === "Backspace" && !text && value.length) onChange(value.slice(0, -1))
            }}
            onBlur={() => typed && add(text)}
          />
          <div className="tag-options" role="group" aria-label="Tags to choose from">
            {options.map((name) => (
              <button key={name} type="button" className="hint-chip" onMouseDown={keepFocus} onClick={() => add(name)}>
                {name}
              </button>
            ))}
            {isNew && (
              <button type="button" className="hint-chip tag-new" onMouseDown={keepFocus} onClick={() => add(text)}>
                + Create “{typed}”
              </button>
            )}
          </div>
        </>
      )}
      <p id={`${id}-help`} className="help">
        {full ? "That's the maximum of 5. Remove one to change it." : `Tap a tag to add it, or type your own. ${value.length} of ${MAX} chosen.`}
      </p>
      {error && <p className="field-error">{error}</p>}
    </div>
  )
}
