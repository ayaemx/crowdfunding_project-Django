import { useEffect, useState } from "react"
import { useSearchParams } from "react-router-dom"
import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { api } from "../lib/api.js"
import ProjectCard from "../components/ProjectCard.jsx"
import { CardSkeletons, Empty, useTitle } from "../components/ui.jsx"

const STATUSES = [
  ["running", "Open now"],
  ["ending", "Ending this week"],
  ["funded", "Fully funded"],
  ["ended", "Finished"],
  ["all", "Everything"],
]
const SORTS = [
  ["newest", "Newest"],
  ["ending", "Closing soonest"],
  ["most_funded", "Most raised"],
  ["popular", "Most backers"],
  ["top_rated", "Best rated"],
]

export default function Discover() {
  useTitle("Discover campaigns")
  const [params, setParams] = useSearchParams()
  const [search, setSearch] = useState(params.get("search") || "")
  const page = Number(params.get("page") || 1)
  const categories = useQuery({ queryKey: ["categories"], queryFn: () => api("/categories/") })

  const set = (key, value) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== "page") next.delete("page")
    setParams(next)
  }

  // Search as you type, after a short pause.
  useEffect(() => {
    const t = setTimeout(() => {
      if ((params.get("search") || "") !== search.trim()) set("search", search.trim())
    }, 350)
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search])

  const query = params.toString()
  const { data, isLoading, isError, isFetching } = useQuery({
    queryKey: ["projects", query],
    queryFn: () => api(`/projects/?${query}`),
    placeholderData: keepPreviousData,
  })

  return (
    <div className="page wrap">
      <header className="page-head">
        <h1 className="h1">Discover campaigns</h1>
        <p className="lead">Every campaign is checked against our rules, and anyone can report one for review.</p>
      </header>

      <div className="filters">
        <div className="field search-field">
          <label htmlFor="q">Search</label>
          <input
            id="q"
            className="input"
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="School, water, a village name…"
            maxLength={100}
          />
        </div>
        <div className="field">
          <label htmlFor="cat">Cause</label>
          <select id="cat" className="select" value={params.get("category") || ""} onChange={(e) => set("category", e.target.value)}>
            <option value="">All causes</option>
            {categories.data?.map((c) => (
              <option key={c.slug} value={c.slug}>
                {c.name}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="status">Show</label>
          <select id="status" className="select" value={params.get("status") || "running"} onChange={(e) => set("status", e.target.value)}>
            {STATUSES.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="sort">Sort by</label>
          <select id="sort" className="select" value={params.get("sort") || "newest"} onChange={(e) => set("sort", e.target.value)}>
            {SORTS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {params.get("tag") && (
        <p className="result-count">
          Tagged “{params.get("tag")}”.{" "}
          <button type="button" className="link link-button" onClick={() => set("tag", "")}>
            Clear tag
          </button>
        </p>
      )}
      {data && (
        <p className="result-count" aria-live="polite">
          {data.count === 0 ? "No campaigns match." : `${data.count} campaign${data.count === 1 ? "" : "s"}`}
        </p>
      )}

      {isLoading && <CardSkeletons count={6} />}
      {isError && <Empty title="We couldn't load campaigns">Check your connection and try again.</Empty>}
      {data?.count === 0 && (
        <Empty title="Nothing here yet">
          Try another word, or switch “Show” to Everything. You can also describe what you care about on the Find a
          cause page.
        </Empty>
      )}
      {data?.results?.length > 0 && (
        <section aria-labelledby="results">
          <h2 id="results" className="sr-only">
            Results
          </h2>
          <div className="grid" style={{ opacity: isFetching ? 0.6 : 1 }}>
            {data.results.map((project, i) => (
              <ProjectCard key={project.id} project={project} first={i === 0} />
            ))}
          </div>
        </section>
      )}
      {data && (data.next || data.previous) && (
        <nav className="pager" aria-label="Pages">
          <button type="button" className="btn btn-outline btn-sm" disabled={!data.previous} onClick={() => set("page", String(page - 1))}>
            Previous
          </button>
          <span className="num">Page {page}</span>
          <button type="button" className="btn btn-outline btn-sm" disabled={!data.next} onClick={() => set("page", String(page + 1))}>
            Next
          </button>
        </nav>
      )}
    </div>
  )
}
