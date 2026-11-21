import { useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { api } from "../lib/api.js"
import { compact, money } from "../lib/format.js"
import ProjectCard from "../components/ProjectCard.jsx"
import { CardSkeletons, Empty, useTitle } from "../components/ui.jsx"

const HINTS = ["Children's education in Upper Egypt", "Clean water for villages", "Medical care that's nearly funded"]

function Ask() {
  const navigate = useNavigate()
  const [text, setText] = useState("")
  const go = (q) => q.trim().length > 1 && navigate(`/find?q=${encodeURIComponent(q.trim())}`)
  return (
    <form
      className="ask"
      role="search"
      onSubmit={(e) => {
        e.preventDefault()
        go(text)
      }}
    >
      <label className="ask-label" htmlFor="ask">
        What would you like to help with?
      </label>
      <div className="ask-row">
        <input
          id="ask"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Describe a cause in your own words"
          maxLength={300}
          autoComplete="off"
        />
        <button type="submit" className="btn btn-primary">
          Find causes
        </button>
      </div>
      <div className="ask-hints">
        {HINTS.map((hint) => (
          <button key={hint} type="button" className="hint-chip" onClick={() => go(hint)}>
            {hint}
          </button>
        ))}
      </div>
    </form>
  )
}

function Row({ title, note, items, link }) {
  if (!items?.length) return null
  return (
    <section className="section" aria-labelledby={title}>
      <div className="wrap">
        <div className="section-head">
          <div>
            <h2 id={title} className="h2">
              {title}
            </h2>
            {note && <p>{note}</p>}
          </div>
          {link}
        </div>
        <div className="scroller">
          {items.map((project) => (
            <ProjectCard key={project.id} project={project} />
          ))}
        </div>
      </div>
    </section>
  )
}

export default function Home() {
  useTitle()
  const { data, isLoading, isError, refetch } = useQuery({ queryKey: ["home"], queryFn: () => api("/home/") })
  const categories = useQuery({ queryKey: ["categories"], queryFn: () => api("/categories/") })
  const spotlight = data?.featured?.[0] || data?.nearly_funded?.[0] || data?.newest?.[0]

  return (
    <>
      <section className="hero">
        <div className="wrap hero-grid">
          <div>
            <h1 className="display">Your people have your back.</h1>
            <p className="lead">
              Ezwa is where neighbours, families and strangers across Egypt fund the causes in front of them: a
              classroom, a clinic, a well. Back a campaign in a minute, or start your own.
            </p>
            <Ask />
            {data && (
              <dl className="hero-stats num">
                <div>
                  <dt>Raised so far</dt>
                  <dd>
                    <strong>{money(data.stats.raised)}</strong>
                  </dd>
                </div>
                <div>
                  <dt>Backers</dt>
                  <dd>
                    <strong>{compact(data.stats.backers)}</strong>
                  </dd>
                </div>
                <div>
                  <dt>Campaigns fully funded</dt>
                  <dd>
                    <strong>{compact(data.stats.funded)}</strong>
                  </dd>
                </div>
              </dl>
            )}
          </div>
          <div className="hero-feature">
            {spotlight ? <ProjectCard project={spotlight} /> : isLoading && <CardSkeletons count={1} />}
          </div>
        </div>
      </section>
      <div className="band" aria-hidden="true" />

      {isError && (
        <div className="wrap section">
          <Empty
            title="We couldn't load campaigns"
            action={
              <button type="button" className="btn btn-outline" onClick={() => refetch()}>
                Try again
              </button>
            }
          >
            Check your connection and try again.
          </Empty>
        </div>
      )}
      {isLoading && (
        <div className="wrap section">
          <CardSkeletons />
        </div>
      )}
      {data && (
        <>
          {data.for_you?.length > 0 && (
            <Row title="For you" note="Running campaigns in causes you've backed before." items={data.for_you} />
          )}
          <Row
            title="Ending soon"
            note="These close in the next ten days. Every pound counts now."
            items={data.ending_soon}
            link={
              <Link className="link" to="/discover?status=ending">
                See all
              </Link>
            }
          />
          <Row title="Almost there" note="Close to their goal. Help push them over the line." items={data.nearly_funded} />
          {categories.data?.length > 0 && (
            <section className="section section-tint" aria-labelledby="causes">
              <div className="wrap">
                <h2 id="causes" className="h2" style={{ marginBottom: "1.25rem" }}>
                  Browse by cause
                </h2>
                <div className="categories">
                  {categories.data.map((c) => (
                    <Link key={c.slug} className="category-pill" to={`/discover?category=${c.slug}`}>
                      {c.name} <span>{c.projects_count}</span>
                    </Link>
                  ))}
                </div>
              </div>
            </section>
          )}
          <Row
            title="New on Ezwa"
            items={data.newest}
            link={
              <Link className="link" to="/discover">
                Discover all
              </Link>
            }
          />
          <section className="section section-tint" aria-labelledby="how">
            <div className="wrap">
              <h2 id="how" className="h2" style={{ marginBottom: "2rem" }}>
                How Ezwa works
              </h2>
              <ol className="steps">
                <li className="step">
                  <h3 className="h3">Tell your story</h3>
                  <p>Say who you&apos;re helping, what it costs and when. Our assistant helps you cover what donors ask.</p>
                </li>
                <li className="step">
                  <h3 className="h3">Your people gather</h3>
                  <p>Share the link. Friends, family and strangers back you, and you post updates as the work happens.</p>
                </li>
                <li className="step">
                  <h3 className="h3">Moderators keep it honest</h3>
                  <p>Anyone can report a campaign. Our team reviews every report and featured request.</p>
                </li>
              </ol>
              <Link to="/start" className="btn btn-primary" style={{ marginTop: "2rem" }}>
                Start a campaign
              </Link>
            </div>
          </section>
        </>
      )}
    </>
  )
}
