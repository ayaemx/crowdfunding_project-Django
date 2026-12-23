import { useEffect, useRef, useState } from "react"
import { useSearchParams } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { api } from "../lib/api.js"
import ProjectCard from "../components/ProjectCard.jsx"
import { CardSkeletons, Empty, Field, useTitle } from "../components/ui.jsx"

const ORDERS = [
  ["", "Best match"],
  ["nearly_funded", "Closest to their goal"],
  ["ending", "Ending soonest"],
]

/** The search lives in the address (?q=, ?cause=, ?first=), so it can be shared and Back works. */
export default function Find() {
  useTitle("Find a cause")
  const [params, setParams] = useSearchParams()
  const q = params.get("q")?.trim() || ""
  const cause = params.get("cause") || ""
  const first = params.get("first") || ""
  const [text, setText] = useState(q)
  const [shownFor, setShownFor] = useState(q)
  if (q !== shownFor) {
    // Back, Forward or a link changed the search: show its words in the box.
    setShownFor(q)
    setText(q)
  }

  const categories = useQuery({ queryKey: ["categories"], queryFn: () => api("/categories/") })
  const active = q.length > 1 || Boolean(cause)
  const result = useQuery({
    queryKey: ["find", q, cause, first],
    enabled: active,
    staleTime: 60_000,
    queryFn: () => api("/assistant/find/", { method: "POST", body: { message: q, category: cause, order: first, lang: "en" } }),
  })

  // On a phone the results start below the screen: bring them up after each search.
  const results = useRef(null)
  const done = result.isSuccess
  useEffect(() => {
    const el = results.current
    if (done && el && el.getBoundingClientRect().top > window.innerHeight * 0.5) el.scrollIntoView({ behavior: "smooth", block: "start" })
  }, [q, cause, done])

  const go = (changes) => {
    const next = { q, cause, first, ...changes }
    setParams(Object.fromEntries(Object.entries(next).filter(([, v]) => v)))
  }

  return (
    <div className="page wrap">
      <header className="page-head">
        <h1 className="h1">Find a cause</h1>
        <p className="lead">Choose a cause, or describe what you&apos;d like to help with.</p>
      </header>

      <div className="find-panel">
        <div>
          <p className="ask-label" id="causes-label">
            Choose a cause
          </p>
          <div className="cause-options" role="group" aria-labelledby="causes-label">
            {categories.data?.map((c) => (
              <button
                key={c.slug}
                type="button"
                className="cause-option"
                aria-pressed={cause === c.slug}
                onClick={() => go(cause === c.slug ? { cause: "" } : { cause: c.slug, q: "" })}
              >
                {c.name}
              </button>
            ))}
          </div>
        </div>

        <form
          role="search"
          onSubmit={(e) => {
            e.preventDefault()
            // New words are a new search, so they shouldn't be held inside the cause picked before.
            if (text.trim().length > 1) go({ q: text.trim(), cause: "" })
          }}
        >
          <label className="ask-label" htmlFor="find-text">
            Or describe it
          </label>
          <div className="ask-row">
            <input
              id="find-text"
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="medical help, school books, Minya…"
              maxLength={300}
              autoComplete="off"
            />
            <button type="submit" className="btn btn-primary" disabled={text.trim().length < 2}>
              Find causes
            </button>
          </div>
        </form>
      </div>

      {active && (
        <section aria-label="Results" className="find-results" ref={results}>
          <div className="find-head">
            <p className="find-reply" role="status">
              {result.isPending ? "Looking through campaigns…" : result.isError ? "" : result.data.reply}
            </p>
            <Field label="Show first">
              {(props) => (
                <select {...props} className="select" value={first} onChange={(e) => go({ first: e.target.value })}>
                  {ORDERS.map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              )}
            </Field>
          </div>
          {result.isPending && <CardSkeletons count={3} />}
          {result.isError && (
            <Empty
              title="We couldn't search right now"
              action={
                <button type="button" className="btn btn-outline" onClick={() => result.refetch()}>
                  Try again
                </button>
              }
            >
              {result.error.message}
            </Empty>
          )}
          {result.data?.projects.length > 0 && (
            <div className="grid">
              {result.data.projects.map((p) => (
                <ProjectCard key={p.id} project={p} reason={p.reason} />
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  )
}
