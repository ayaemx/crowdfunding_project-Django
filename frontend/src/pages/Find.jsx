import { useEffect, useRef, useState } from "react"
import { useSearchParams } from "react-router-dom"
import { api, ApiError } from "../lib/api.js"
import ProjectCard from "../components/ProjectCard.jsx"
import { useTitle } from "../components/ui.jsx"

const SUGGESTIONS = [
  "Children's education in Upper Egypt",
  "Clean water for a village",
  "Medical care that's nearly funded",
  "Help a small farmer",
]

export default function Find() {
  useTitle("Find a cause")
  const [params] = useSearchParams()
  const [turns, setTurns] = useState([]) // { role: "me" | "ai", text, projects? }
  const [text, setText] = useState("")
  const [busy, setBusy] = useState(false)
  const started = useRef(false)
  const endRef = useRef(null)

  async function ask(message) {
    const query = message.trim()
    if (query.length < 2 || busy) return
    setTurns((t) => [...t, { role: "me", text: query }])
    setText("")
    setBusy(true)
    try {
      const data = await api("/assistant/find/", { method: "POST", body: { message: query, lang: "en" } })
      setTurns((t) => [...t, { role: "ai", text: data.reply, projects: data.projects || [] }])
    } catch (err) {
      const message = err instanceof ApiError ? err.message : "Something went wrong. Please try again."
      setTurns((t) => [...t, { role: "ai", text: message, projects: [] }])
    } finally {
      setBusy(false)
    }
  }

  // If the user arrived from the home search (?q=...), ask it once.
  useEffect(() => {
    const q = params.get("q")
    if (q && !started.current) {
      started.current = true
      ask(q)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" })
  }, [turns, busy])

  return (
    <div className="page wrap narrow">
      <header className="page-head">
        <h1 className="h1">Find a cause</h1>
        <p className="lead">
          Tell me what you care about, in your own words, and I&apos;ll point you to real campaigns that match.
        </p>
      </header>

      <div className="finder">
        {turns.length === 0 && (
          <div className="suggestion">
            {SUGGESTIONS.map((s) => (
              <button key={s} type="button" className="hint-chip" onClick={() => ask(s)}>
                {s}
              </button>
            ))}
          </div>
        )}

        {turns.map((turn, i) => (
          <div key={i} className={`chat-turn ${turn.role === "me" ? "bubble-me" : "bubble-ai"}`}>
            <p>{turn.text}</p>
            {turn.projects?.length > 0 && (
              <div className="grid" style={{ marginTop: "1rem" }}>
                {turn.projects.map((p) => (
                  <ProjectCard key={p.id} project={p} reason={p.reason} />
                ))}
              </div>
            )}
          </div>
        ))}

        {busy && (
          <div className="chat-turn bubble-ai">
            <p className="typing" aria-live="polite">
              Looking through campaigns…
            </p>
          </div>
        )}
        <div ref={endRef} />
      </div>

      <form
        className="ask"
        role="search"
        onSubmit={(e) => {
          e.preventDefault()
          ask(text)
        }}
      >
        <div className="ask-row">
          <input
            className="input"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Describe a cause you'd like to support"
            maxLength={500}
            autoComplete="off"
            aria-label="Describe a cause"
          />
          <button type="submit" className="btn btn-primary" disabled={busy || text.trim().length < 2}>
            {busy ? "Finding…" : "Find causes"}
          </button>
        </div>
      </form>
    </div>
  )
}
