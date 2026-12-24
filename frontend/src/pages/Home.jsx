import { useEffect, useRef, useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { api } from "../lib/api.js"
import { compact, money } from "../lib/format.js"
import ProjectCard from "../components/ProjectCard.jsx"
import groupStill from "../assets/ezwa-group.webp"
import group from "../assets/ezwa-group-talk.webp"
import { CardSkeletons, Empty, useTitle } from "../components/ui.jsx"

const HINTS = ["Children's education in Upper Egypt", "Clean water for villages", "Medical care that's nearly funded"]


function useTypewriter(words, { type = 75, del = 40, hold = 1500 } = {}) {
  const [i, setI] = useState(0)
  const [text, setText] = useState("")
  const [mode, setMode] = useState("typing")
  useEffect(() => {
    const word = words[i % words.length]
    let t
    if (mode === "typing") {
      t = setTimeout(
        () => (text.length < word.length ? setText(word.slice(0, text.length + 1)) : setMode("holding")),
        text.length < word.length ? type : hold,
      )
    } else if (mode === "holding") {
      t = setTimeout(() => setMode("deleting"), hold)
    } else {
      t = setTimeout(() => {
        if (text.length > 0) setText(word.slice(0, text.length - 1))
        else {
          setMode("typing")
          setI((v) => v + 1)
        }
      }, del)
    }
    return () => clearTimeout(t)
  }, [text, mode, i, words, type, del, hold])
  return text
}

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

const TAGLINES = [
  "عزوتك معاك — اسنِد قضية قريبة منك، أو ابدأ قضيتك بنفسك.",
  "Your people have your back — back a cause near you, or start your own.",
  "Les tiens sont à vos côtés — soutenez une cause, ou lancez la vôtre.",
  "Tu gente te respalda — apoya una causa, o empieza la tuya.",
]

function HeroMascot() {
  const line = useTypewriter(TAGLINES, { type: 30, del: 14, hold: 2200 })
  const [still] = useState(() => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false)
  const stage = useRef(null)
  const setVars = (mx, my) => {
    const el = stage.current
    if (!el) return
    el.style.setProperty("--mx", String(mx))
    el.style.setProperty("--my", String(my))
  }
  const onMove = (e) => {
    const el = stage.current
    if (!el) return
    const r = el.getBoundingClientRect()
    setVars(((e.clientX - (r.left + r.width / 2)) / r.width).toFixed(3), ((e.clientY - (r.top + r.height / 2)) / r.height).toFixed(3))
  }
  return (
    <div className="group-hero" ref={stage} onMouseMove={onMove} onMouseLeave={() => setVars(0, 0)}>
      <div className="group-stage">
        <picture>
          <source media="(prefers-reduced-motion: reduce)" srcSet={groupStill} />
          <img
            className="group-img"
            src={group}
            width="804"
            height="770"
            fetchPriority="high"
            alt="A grandmother surrounded by her family — her ezwa."
          />
        </picture>
      </div>
      <p className="group-speech" dir="auto">
        {still ? TAGLINES[0] : line}
        <span className="caret" aria-hidden="true" />
      </p>
    </div>
  )
}

/** Counts up from zero the first time it scrolls into view. Screen readers get the final number. */
function CountUp({ value, format }) {
  const ref = useRef(null)
  const [shown, setShown] = useState(0)
  useEffect(() => {
    const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches
    let frame
    const run = () => {
      const start = performance.now()
      const tick = (now) => {
        const t = still ? 1 : Math.min(1, Math.max(0, now - start) / 1600)
        setShown(Math.round(value * (1 - (1 - t) ** 3)))
        if (t < 1) frame = requestAnimationFrame(tick)
      }
      frame = requestAnimationFrame(tick)
    }
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return
      observer.disconnect()
      run()
    })
    observer.observe(ref.current)
    return () => {
      observer.disconnect()
      cancelAnimationFrame(frame)
    }
  }, [value])
  return (
    <span ref={ref}>
      <span aria-hidden="true">{format(shown)}</span>
      <span className="sr-only">{format(value)}</span>
    </span>
  )
}

function Impact({ stats, demo }) {
  const items = [
    ["Raised so far", Number(stats.raised), money],
    ["Backers", stats.backers, compact],
    ["Campaigns", stats.campaigns, compact],
    ["Fully funded", stats.funded, compact],
  ]
  return (
    <section className="impact" aria-label="Ezwa in numbers">
      <div className="wrap">
        <dl className="impact-list num">
          {items.map(([label, value, format]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>
                <CountUp value={value} format={(n) => format(n)} />
              </dd>
            </div>
          ))}
        </dl>
        {demo && <p className="impact-note">Demo site: sample campaigns and numbers are fictional, and no money is collected.</p>}
      </div>
    </section>
  )
}

export default function Home() {
  useTitle()
  const { data, isLoading, isError, refetch } = useQuery({ queryKey: ["home"], queryFn: () => api("/home/") })
  const categories = useQuery({ queryKey: ["categories"], queryFn: () => api("/categories/") })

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
          </div>
          <HeroMascot />
        </div>
      </section>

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
          {data.stats.campaigns > 0 && <Impact stats={data.stats} demo={data.has_demo_data} />}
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
          <Row title="Featured" note="Hand-picked by our team." items={data.featured} />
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
