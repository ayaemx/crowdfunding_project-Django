import { useEffect, useRef, useState } from "react"
import { Link, useLocation, useNavigate, useParams } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { api } from "../lib/api.js"
import { useAuth } from "../lib/auth.jsx"
import { compact, date, daysLeftLabel, money, timeAgo } from "../lib/format.js"
import Cover from "../components/Cover.jsx"
import ProjectCard from "../components/ProjectCard.jsx"
import { Avatar, Dialog, Empty, Field, FormError, Progress, useTitle, useToast } from "../components/ui.jsx"

const PRESETS = [50, 100, 250, 500]
const REPORT_TYPES = [
  ["fraud", "Fraud or scam"],
  ["inappropriate_content", "Inappropriate content"],
  ["spam", "Spam"],
  ["copyright", "Uses someone else's photos or work"],
  ["harassment", "Harassment"],
  ["other", "Something else"],
]

function Gallery({ pictures, title, category }) {
  const [index, setIndex] = useState(0)
  if (!pictures.length)
    return (
      <figure className="gallery-main">
        <Cover category={category} />
      </figure>
    )
  const current = pictures[Math.min(index, pictures.length - 1)]
  return (
    <div>
      <figure className="gallery-main">
        <Cover src={current.url} category={category} alt={`${title} — ${index + 1} of ${pictures.length}`} fetchPriority="high" />
      </figure>
      {pictures.length > 1 && (
        <div className="thumbs">
          {pictures.map((p, i) => (
            <button
              key={p.id}
              type="button"
              className="thumb"
              aria-current={i === index}
              aria-label={`Show photo ${i + 1}`}
              onClick={() => setIndex(i)}
            >
              <Cover src={p.url} category={category} loading="lazy" />
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

function DonateDialog({ project, open, onClose }) {
  const queryClient = useQueryClient()
  const toast = useToast()
  const [amount, setAmount] = useState("100")
  const [message, setMessage] = useState("")
  const [anonymous, setAnonymous] = useState(false)
  const remaining = Math.max(0, Number(project.target) - Number(project.raised))
  const attempt = useRef({})
  const attemptKey = (value) => {
    if (attempt.current.amount !== value) attempt.current = { amount: value, key: crypto.randomUUID() }
    return attempt.current.key
  }
  const mutation = useMutation({
    mutationFn: () =>
      api(`/projects/${project.id}/donate/`, {
        method: "POST",
        body: { amount, message, is_anonymous: anonymous },
        // Same attempt, same key: a double click or a retry after a dropped connection donates once.
        headers: { "Idempotency-Key": attemptKey(amount) },
      }),
    onSuccess: (data) => {
      attempt.current = {}
      queryClient.setQueryData(["project", String(project.id)], data.project)
      queryClient.invalidateQueries({ queryKey: ["backers", String(project.id)] })
      queryClient.invalidateQueries({ queryKey: ["home"] })
      onClose()
      toast(`Thank you. ${money(amount)} is now part of ${project.title}.`)
    },
  })
  const fieldError = (name) => mutation.error?.fields?.[name]?.[0]

  return (
    <Dialog open={open} onClose={onClose} title="Back this campaign">
      <form
        onSubmit={(e) => {
          e.preventDefault()
          mutation.mutate()
        }}
      >
        <p className="notice notice-warm" style={{ marginBottom: "1.25rem" }}>
          This is a portfolio demo: no money is charged. Donations are recorded so you can see the whole flow.
        </p>
        <FormError error={!mutation.error?.fields?.amount && mutation.error?.message} />
        <fieldset className="field" style={{ border: 0, padding: 0, margin: "0 0 1.1rem" }}>
          <legend>Amount (EGP)</legend>
          <div className="amounts">
            {PRESETS.map((value) => (
              <button
                key={value}
                type="button"
                className="amount num"
                aria-pressed={Number(amount) === value}
                onClick={() => setAmount(String(value))}
              >
                {value}
              </button>
            ))}
          </div>
          <div className="prefix-input">
            <span aria-hidden="true">EGP</span>
            <input
              className="input num"
              type="number"
              inputMode="decimal"
              min="10"
              max="1000000"
              step="0.01"
              required
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              aria-label="Amount in Egyptian pounds"
              aria-describedby="amount-help"
            />
          </div>
          <p id="amount-help" className="help">
            From 10 to 1,000,000 EGP. {remaining > 0 && `${money(remaining)} still needed.`}
          </p>
          {fieldError("amount") && <p className="field-error">{fieldError("amount")}</p>}
        </fieldset>
        <Field label="A message for the creator" optional error={fieldError("message")}>
          {(props) => (
            <textarea
              {...props}
              className="textarea"
              style={{ minHeight: 90 }}
              maxLength={500}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
            />
          )}
        </Field>
        <label className="check">
          <input type="checkbox" checked={anonymous} onChange={(e) => setAnonymous(e.target.checked)} />
          Don&apos;t show my name on the backers list
        </label>
        <div className="dialog-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="btn btn-give" disabled={mutation.isPending}>
            {mutation.isPending ? "Sending…" : `Give ${amount ? money(amount) : ""}`}
          </button>
        </div>
      </form>
    </Dialog>
  )
}

function ReportDialog({ project, open, onClose }) {
  const toast = useToast()
  const queryClient = useQueryClient()
  const [type, setType] = useState("fraud")
  const [description, setDescription] = useState("")
  const mutation = useMutation({
    mutationFn: () => api(`/projects/${project.id}/report/`, { method: "POST", body: { report_type: type, description } }),
    onSuccess: () => {
      onClose()
      queryClient.invalidateQueries({ queryKey: ["project", String(project.id)] })
      toast("Thanks. Our moderators will review this campaign.")
    },
  })
  return (
    <Dialog open={open} onClose={onClose} title="Report this campaign">
      <form
        onSubmit={(e) => {
          e.preventDefault()
          mutation.mutate()
        }}
      >
        <p className="muted" style={{ marginBottom: "1rem" }}>
          Reports are private. The creator won&apos;t see who sent them.
        </p>
        <FormError error={!mutation.error?.fields && mutation.error?.message} />
        <Field label="What's wrong?">
          {(props) => (
            <select {...props} className="select" value={type} onChange={(e) => setType(e.target.value)}>
              {REPORT_TYPES.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label="Tell us more" help="What did you notice? Links help." error={mutation.error?.fields?.description?.[0]}>
          {(props) => (
            <textarea
              {...props}
              className="textarea"
              style={{ minHeight: 110 }}
              minLength={10}
              maxLength={1000}
              required
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          )}
        </Field>
        <div className="dialog-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="btn btn-danger" disabled={mutation.isPending}>
            Send report
          </button>
        </div>
      </form>
    </Dialog>
  )
}

function Rate({ project }) {
  const queryClient = useQueryClient()
  const [hover, setHover] = useState(0)
  const mutation = useMutation({
    mutationFn: (rating) => api(`/projects/${project.id}/rate/`, { method: "POST", body: { rating } }),
    onSuccess: (data) => queryClient.setQueryData(["project", String(project.id)], data),
  })
  const current = hover || project.viewer.my_rating || 0
  return (
    <div>
      <p style={{ fontWeight: 600 }}>{project.viewer.my_rating ? "Your rating" : "You backed this. How is it going?"}</p>
      <div className="stars" role="radiogroup" aria-label="Rate this campaign" tabIndex={-1} onMouseLeave={() => setHover(0)}>
        {[1, 2, 3, 4, 5].map((n) => (
          <button
            key={n}
            type="button"
            role="radio"
            aria-checked={project.viewer.my_rating === n}
            aria-label={`${n} star${n === 1 ? "" : "s"}`}
            className={`star ${n <= current ? "on" : ""}`}
            onMouseEnter={() => setHover(n)}
            onFocus={() => setHover(n)}
            onBlur={() => setHover(0)}
            onClick={() => mutation.mutate(n)}
          >
            ★
          </button>
        ))}
      </div>
    </div>
  )
}

function FundingPanel({ project, onDonate, onReport }) {
  const { user } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const toast = useToast()
  const v = project.viewer

  const share = async () => {
    const url = window.location.href.split("?")[0]
    try {
      if (navigator.share) await navigator.share({ title: project.title, url })
      else {
        await navigator.clipboard.writeText(url)
        toast("Link copied. Share it with your people.")
      }
    } catch {
      /* the visitor closed the share sheet */
    }
  }

  return (
    <aside className="panel" aria-label="Funding">
      <div>
        <p className="panel-raised num">{money(project.raised, project.currency)}</p>
        <p className="panel-of num">raised of {money(project.target, project.currency)} goal</p>
      </div>
      <Progress percent={project.funded_percent} large />
      <div className="panel-stats num">
        <div>
          <strong>{Math.round(project.funded_percent)}%</strong>
          <span>funded</span>
        </div>
        <div>
          <strong>{compact(project.backers)}</strong>
          <span>backer{project.backers === 1 ? "" : "s"}</span>
        </div>
        <div>
          <strong>{project.status === "running" ? project.days_left : "–"}</strong>
          <span>{project.status === "running" ? "days left" : daysLeftLabel(project).toLowerCase()}</span>
        </div>
      </div>
      {v.can_donate && (
        <button type="button" className="btn btn-give btn-block" onClick={onDonate}>
          Back this campaign
        </button>
      )}
      {!user && project.status === "running" && (
        <button
          type="button"
          className="btn btn-give btn-block"
          onClick={() => navigate(`/login?next=${encodeURIComponent(location.pathname)}`)}
        >
          Sign in to back this campaign
        </button>
      )}
      {!v.can_donate && user && project.status !== "running" && <p className="notice">{daysLeftLabel(project)}.</p>}
      {v.is_owner && (
        <Link className="btn btn-outline btn-block" to="/dashboard">
          Manage in your dashboard
        </Link>
      )}
      <div className="panel-actions">
        <button type="button" className="btn btn-outline btn-sm" onClick={share}>
          Share
        </button>
        {user && !v.is_owner && !v.has_reported && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={onReport}>
            Report
          </button>
        )}
      </div>
      {v.can_rate && <Rate project={project} />}
      <div className="creator">
        <Avatar person={project.owner} size={44} />
        <div>
          <p style={{ fontWeight: 600 }}>{project.owner.name}</p>
          <p className="muted" style={{ fontSize: "0.88rem" }}>
            Started this campaign {timeAgo(project.created_at)}
          </p>
        </div>
      </div>
    </aside>
  )
}

function Updates({ project }) {
  const queryClient = useQueryClient()
  const [title, setTitle] = useState("")
  const [body, setBody] = useState("")
  const { data = [] } = useQuery({
    queryKey: ["updates", String(project.id)],
    queryFn: () => api(`/projects/${project.id}/updates/`),
  })
  const mutation = useMutation({
    mutationFn: () => api(`/projects/${project.id}/updates/`, { method: "POST", body: { title, body } }),
    onSuccess: () => {
      setTitle("")
      setBody("")
      queryClient.invalidateQueries({ queryKey: ["updates", String(project.id)] })
      queryClient.invalidateQueries({ queryKey: ["project", String(project.id)] })
    },
  })
  return (
    <div style={{ display: "grid", gap: "2rem" }}>
      {project.viewer.can_post_update && (
        <form
          className="notice"
          onSubmit={(e) => {
            e.preventDefault()
            mutation.mutate()
          }}
        >
          <h3 className="h3" style={{ marginBottom: "0.75rem" }}>
            Post an update for your backers
          </h3>
          <Field label="Headline" error={mutation.error?.fields?.title?.[0]}>
            {(props) => (
              <input {...props} className="input" maxLength={120} required value={title} onChange={(e) => setTitle(e.target.value)} />
            )}
          </Field>
          <Field label="What happened?" error={mutation.error?.fields?.body?.[0]}>
            {(props) => (
              <textarea {...props} className="textarea" maxLength={5000} required value={body} onChange={(e) => setBody(e.target.value)} />
            )}
          </Field>
          <button type="submit" className="btn btn-primary" disabled={mutation.isPending}>
            Publish update
          </button>
        </form>
      )}
      {data.length === 0 ? (
        <p className="muted">No updates yet. Creators post news here as the work happens.</p>
      ) : (
        <div className="timeline">
          {data.map((u) => (
            <article key={u.id}>
              <p className="muted" style={{ fontSize: "0.88rem" }}>
                {date(u.created_at)}
              </p>
              <h3 className="h3">{u.title}</h3>
              <p className="prose" style={{ fontSize: "1rem" }}>
                {u.body}
              </p>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}

function Backers({ project }) {
  const { data = [], isLoading } = useQuery({
    queryKey: ["backers", String(project.id)],
    queryFn: () => api(`/projects/${project.id}/backers/`),
  })
  if (isLoading) return null
  if (!data.length) return <p className="muted">No backers yet. Be the first.</p>
  return (
    <ul className="backers">
      {data.map((b) => (
        <li key={b.id} className="backer">
          <Avatar person={b} />
          <div>
            <p style={{ color: "var(--ink)" }}>
              <strong>{b.name}</strong> gave <strong className="num">{money(b.amount)}</strong>{" "}
              <span className="muted">{timeAgo(b.donation_date)}</span>
            </p>
            {b.message && <p>“{b.message}”</p>}
          </div>
        </li>
      ))}
    </ul>
  )
}

/** The box for a new comment, or for a reply when it opens under a comment. */
function CommentForm({ project, parent = null, label, start = "", submit = "Post", onDone, onCancel }) {
  const queryClient = useQueryClient()
  const [text, setText] = useState(start)
  const box = useRef(null)
  const add = useMutation({
    mutationFn: () => api(`/comments/project/${project.id}/`, { method: "POST", body: { content: text, parent } }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["comments", String(project.id)] })
      setText("")
      onDone?.()
    },
  })
  useEffect(() => {
    if (!onCancel) return // only a reply box takes the focus when it appears
    const area = box.current?.querySelector("textarea")
    area?.focus({ preventScroll: true })
    area?.setSelectionRange(area.value.length, area.value.length)
    box.current?.scrollIntoView?.({ block: "nearest", behavior: "smooth" })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  return (
    <form
      ref={box}
      className={onCancel ? "reply-form" : "comment-form"}
      onSubmit={(e) => {
        e.preventDefault()
        add.mutate()
      }}
    >
      <Field label={label} error={add.error?.fields?.content?.[0] || (!add.error?.fields && add.error?.message)}>
        {(props) => (
          <textarea
            {...props}
            className="textarea"
            style={{ minHeight: onCancel ? 64 : 90 }}
            maxLength={1000}
            required
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => e.key === "Escape" && onCancel?.()}
          />
        )}
      </Field>
      <div className="form-actions-inline">
        <button type="submit" className="btn btn-primary btn-sm" disabled={add.isPending || !text.trim()}>
          {add.isPending ? "Posting…" : submit}
        </button>
        {onCancel && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
    </form>
  )
}

function ReportCommentDialog({ project, comment, onClose }) {
  const toast = useToast()
  const queryClient = useQueryClient()
  const [type, setType] = useState("spam")
  const [details, setDetails] = useState("")
  const mutation = useMutation({
    mutationFn: () => {
      const reason = REPORT_TYPES.find(([value]) => value === type)[1]
      const extra = details.trim()
      const description = extra ? `${reason}: ${extra}` : `Reported as: ${reason}`
      return api(`/comments/${comment.id}/report/`, { method: "POST", body: { report_type: type, description } })
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["comments", String(project.id)] })
      onClose()
      toast("Thanks. Our moderators will review this comment.")
    },
  })
  return (
    <Dialog open onClose={onClose} title="Report this comment">
      <form
        onSubmit={(e) => {
          e.preventDefault()
          mutation.mutate()
        }}
      >
        <p className="muted" style={{ marginBottom: "1rem" }}>
          Reports are private. The comment is hidden for you while our moderators review it.
        </p>
        <FormError error={mutation.error?.message} />
        <Field label="What's wrong?">
          {(props) => (
            <select {...props} className="select" value={type} onChange={(e) => setType(e.target.value)}>
              {REPORT_TYPES.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label="Anything to add?" optional>
          {(props) => (
            <textarea {...props} className="textarea" style={{ minHeight: 80 }} maxLength={400} value={details} onChange={(e) => setDetails(e.target.value)} />
          )}
        </Field>
        <div className="dialog-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="btn btn-danger" disabled={mutation.isPending}>
            Send report
          </button>
        </div>
      </form>
    </Dialog>
  )
}

function Comment({ comment, thread, project, user, replyingTo, setReplyingTo, onDelete, onReport }) {
  const [revealed, setRevealed] = useState(false)
  // A report the moderators turned down no longer hides the comment.
  const reported = Boolean(comment.my_report) && comment.my_report !== "dismissed"
  const isReply = comment.id !== thread.id
  return (
    <div className="comment">
      {reported && !revealed ? (
        <span className="comment-flag" aria-hidden="true">
          !
        </span>
      ) : (
        <Avatar person={comment.author} />
      )}
      <div className="comment-body">
        {reported && (
          <p className="comment-reported">
            <strong>You reported this comment.</strong>{" "}
            {comment.my_report === "approved" ? "Our moderators removed it. Thank you." : "Our moderators will review it."}{" "}
            {comment.content && (
              <button type="button" className="link" aria-expanded={revealed} onClick={() => setRevealed((v) => !v)}>
                {revealed ? "Hide comment" : "Show comment"}
              </button>
            )}
          </p>
        )}
        {(!reported || (revealed && comment.content)) && (
          <>
            <div className="comment-meta">
              <strong>{comment.author.name}</strong>
              <span>{timeAgo(comment.created_at)}</span>
            </div>
            <p className="comment-text" dir="auto">
              {comment.content}
            </p>
            <div className="comment-actions">
              {user && !reported && (
                <button type="button" aria-expanded={replyingTo === comment.id} onClick={() => setReplyingTo(replyingTo === comment.id ? null : comment.id)}>
                  Reply
                </button>
              )}
              {comment.can_delete && (
                <button type="button" onClick={() => onDelete(comment)}>
                  Delete
                </button>
              )}
              {user && user.id !== comment.author.id && !comment.my_report && (
                <button type="button" onClick={() => onReport(comment)}>
                  Report
                </button>
              )}
            </div>
          </>
        )}
        {user && !reported && replyingTo === comment.id && (
          // Threads are one level deep: answering a reply joins the same thread and names the person.
          <CommentForm
            project={project}
            parent={thread.id}
            label={`Reply to ${comment.author.name}`}
            start={isReply ? `@${comment.author.name} ` : ""}
            submit="Reply"
            onDone={() => setReplyingTo(null)}
            onCancel={() => setReplyingTo(null)}
          />
        )}
        {comment.replies?.length > 0 && (
          <div className="replies">
            {comment.replies.map((r) => (
              <Comment
                key={r.id}
                comment={r}
                thread={thread}
                project={project}
                user={user}
                replyingTo={replyingTo}
                setReplyingTo={setReplyingTo}
                onDelete={onDelete}
                onReport={onReport}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

function Comments({ project }) {
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const key = ["comments", String(project.id)]
  const [replyingTo, setReplyingTo] = useState(null) // comment id
  const [reporting, setReporting] = useState(null) // comment
  const { data = [] } = useQuery({ queryKey: key, queryFn: () => api(`/comments/project/${project.id}/`) })
  const remove = useMutation({
    mutationFn: (c) => api(`/comments/${c.id}/`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: key }),
  })

  return (
    <div>
      {user ? (
        <CommentForm project={project} label="Ask a question or leave encouragement" />
      ) : (
        <p className="notice" style={{ marginBottom: "1rem" }}>
          <Link className="link" to={`/login?next=/campaigns/${project.id}`}>
            Sign in
          </Link>{" "}
          to join the conversation.
        </p>
      )}
      {data.length === 0 ? (
        <p className="muted">No comments yet.</p>
      ) : (
        data.map((c) => (
          <Comment
            key={c.id}
            comment={c}
            thread={c}
            project={project}
            user={user}
            replyingTo={replyingTo}
            setReplyingTo={setReplyingTo}
            onDelete={(c) => window.confirm("Delete this comment?") && remove.mutate(c)}
            onReport={setReporting}
          />
        ))
      )}
      {reporting && <ReportCommentDialog project={project} comment={reporting} onClose={() => setReporting(null)} />}
    </div>
  )
}

export default function Campaign() {
  const id = String(parseInt(useParams().id, 10)) // "12-clean-water" is campaign 12
  const [tab, setTab] = useState("story")
  const [donating, setDonating] = useState(false)
  const [reporting, setReporting] = useState(false)
  const { data: project, isLoading, error } = useQuery({ queryKey: ["project", id], queryFn: () => api(`/projects/${id}/`) })
  const similar = useQuery({
    queryKey: ["similar", id],
    queryFn: () => api(`/projects/${id}/similar/`),
    enabled: Boolean(project),
  })
  useTitle(error ? "Campaign not available" : project?.title)

  if (isLoading) return <div className="page wrap" aria-busy="true"><div className="skeleton" style={{ height: 420 }} /></div>
  if (error)
    return (
      <div className="page wrap">
        <Empty title={error.status === 404 ? "This campaign isn't available" : "We couldn't load this campaign"} action={<Link className="btn btn-primary" to="/discover">Browse campaigns</Link>}>
          {error.status === 404 ? "It may have been removed by its creator or by our moderators." : error.message}
        </Empty>
      </div>
    )

  const tabs = [
    ["story", "Story"],
    ["updates", "Updates", project.updates_count],
    ["backers", "Backers", project.backers],
    ["comments", "Comments"],
  ]

  return (
    <div className="page wrap">
      {project.status === "hidden" && (
        <p className="form-error" style={{ marginBottom: "1.5rem" }}>
          Our moderators have hidden this campaign, so only you can see it. Check your email for details or contact us.
        </p>
      )}
      {project.viewer.is_owner && project.featured_status === "requested" && (
        <p className="notice" style={{ marginBottom: "1.5rem" }}>
          You asked for this campaign to be featured. A moderator will review it soon.
        </p>
      )}
      <header className="campaign-head">
        {project.category && (
          <Link className="card-category" to={`/discover?category=${project.category.slug}`} style={{ textDecoration: "none" }}>
            {project.category.name}
          </Link>
        )}
        <h1 className="h1">{project.title}</h1>
        {project.summary && <p className="lead">{project.summary}</p>}
        <div className="meta">
          <span>by {project.owner.name}</span>
          <span>{daysLeftLabel(project)}</span>
          {project.rating && (
            <span>
              ★ {project.rating} from {project.rating_count} backer{project.rating_count === 1 ? "" : "s"}
            </span>
          )}
        </div>
      </header>

      <div className="campaign-layout">
        <div>
          <Gallery pictures={project.pictures} title={project.title} category={project.category} />
          <div className="tabs" role="tablist" aria-label="Campaign sections">
            {tabs.map(([key, label, count]) => (
              <button
                key={key}
                id={`tab-${key}`}
                type="button"
                role="tab"
                className="tab"
                aria-selected={tab === key}
                aria-controls={`panel-${key}`}
                onClick={() => setTab(key)}
              >
                {label}
                {count > 0 && <span className="count">{count}</span>}
              </button>
            ))}
          </div>
          <div id={`panel-${tab}`} role="tabpanel" aria-labelledby={`tab-${tab}`}>
            {tab === "story" && (
              <div style={{ display: "grid", gap: "1.5rem" }}>
                <p className="prose">{project.details}</p>
                {project.tags.length > 0 && (
                  <div className="tags">
                    {project.tags.map((t) => (
                      <Link key={t} className="tag" to={`/discover?tag=${encodeURIComponent(t)}&status=all`}>
                        #{t}
                      </Link>
                    ))}
                  </div>
                )}
                {project.status === "cancelled" && project.cancel_reason && (
                  <p className="notice">The creator cancelled this campaign: “{project.cancel_reason}”</p>
                )}
              </div>
            )}
            {tab === "updates" && <Updates project={project} />}
            {tab === "backers" && <Backers project={project} />}
            {tab === "comments" && <Comments project={project} />}
          </div>
        </div>
        <FundingPanel project={project} onDonate={() => setDonating(true)} onReport={() => setReporting(true)} />
      </div>

      {similar.data?.length > 0 && (
        <section className="section" aria-labelledby="similar">
          <h2 id="similar" className="h2" style={{ marginBottom: "1.5rem" }}>
            Similar campaigns
          </h2>
          <div className="grid">
            {similar.data.slice(0, 3).map((p) => (
              <ProjectCard key={p.id} project={p} />
            ))}
          </div>
        </section>
      )}

      <DonateDialog project={project} open={donating} onClose={() => setDonating(false)} />
      <ReportDialog project={project} open={reporting} onClose={() => setReporting(false)} />
    </div>
  )
}
