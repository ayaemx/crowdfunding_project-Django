import { useState } from "react"
import { Link } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { api, ApiError } from "../lib/api.js"
import { campaignPath, date, money } from "../lib/format.js"
import { CardSkeletons, Dialog, Empty, Field, FormError, useTitle, useToast } from "../components/ui.jsx"

const TABS = [
  ["featured", "Featured requests", "featured_requests"],
  ["reports", "Reported campaigns", "open_project_reports"],
  ["hidden", "Hidden campaigns", "hidden_projects"],
  ["comments", "Reported comments", "open_comment_reports"],
]

function useAction(onDone) {
  const toast = useToast()
  return useMutation({
    mutationFn: ({ path, body }) => api(path, { method: "POST", body: body || {} }),
    onSuccess: () => {
      toast("Done.")
      onDone()
    },
    onError: (err) => toast(err instanceof ApiError ? err.message : "Couldn't complete that action."),
  })
}

function HideDialog({ title, open, onClose, onConfirm, busy }) {
  const [reason, setReason] = useState("")
  const [error, setError] = useState(null)
  return (
    <Dialog open={open} onClose={onClose} title={title}>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (!reason.trim()) return setError("Say why, so the creator understands.")
          onConfirm(reason.trim())
        }}
        noValidate
      >
        <FormError error={error} />
        <Field label="Reason (shown to the creator)">
          {(props) => <textarea {...props} className="textarea" value={reason} maxLength={500} onChange={(e) => setReason(e.target.value)} required />}
        </Field>
        <div className="dialog-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="btn btn-danger" disabled={busy}>
            {busy ? "Hiding…" : "Hide campaign"}
          </button>
        </div>
      </form>
    </Dialog>
  )
}

function ProjectLine({ project }) {
  return (
    <div className="mine-info">
      <div>
        <h3 className="h3">
          <Link to={campaignPath(project)}>{project.title}</Link>
        </h3>
        <p className="muted num">
          {money(project.raised, project.currency)} raised · {project.backers} backer{project.backers === 1 ? "" : "s"} ·{" "}
          {project.category?.name || "No category"}
        </p>
      </div>
    </div>
  )
}

function FeaturedTab({ invalidate }) {
  const q = useQuery({ queryKey: ["mod", "featured"], queryFn: () => api("/moderation/featured/") })
  const act = useAction(invalidate)
  if (q.isLoading) return <CardSkeletons count={2} />
  if (!q.data?.length) return <Empty title="No featured requests">Nothing waiting for review.</Empty>
  return (
    <div className="mine">
      {q.data.map((project) => (
        <div className="mine-row" key={project.id}>
          <ProjectLine project={project} />
          <div className="mine-actions">
            <button type="button" className="btn btn-primary btn-sm" disabled={act.isPending} onClick={() => act.mutate({ path: `/moderation/featured/${project.id}/approve/` })}>
              Approve
            </button>
            <button type="button" className="btn btn-ghost btn-sm" disabled={act.isPending} onClick={() => act.mutate({ path: `/moderation/featured/${project.id}/decline/` })}>
              Decline
            </button>
          </div>
        </div>
      ))}
    </div>
  )
}

function ReportsTab({ invalidate }) {
  const q = useQuery({ queryKey: ["mod", "reports"], queryFn: () => api("/moderation/reports/") })
  const act = useAction(invalidate)
  const [hiding, setHiding] = useState(null) // project id
  if (q.isLoading) return <CardSkeletons count={2} />
  if (!q.data?.length) return <Empty title="No open reports">No campaigns are awaiting review.</Empty>
  return (
    <div className="mine">
      {q.data.map((item) => (
        <div className="mod-item" key={item.project.id}>
          <div className="mine-row">
            <ProjectLine project={item.project} />
            <div className="mine-actions">
              <button type="button" className="btn btn-ghost btn-sm" disabled={act.isPending} onClick={() => act.mutate({ path: `/moderation/reports/${item.project.id}/dismiss/` })}>
                Dismiss reports
              </button>
              <button type="button" className="btn btn-danger btn-sm" onClick={() => setHiding(item.project.id)}>
                Hide campaign
              </button>
            </div>
          </div>
          <ul className="mod-reports">
            {item.reports.map((r) => (
              <li className="mod-report" key={r.id}>
                <strong>{r.type}</strong> · {r.reporter?.name} · {date(r.created_at)}
                <p>{r.description}</p>
              </li>
            ))}
          </ul>
          <HideDialog
            title={`Hide “${item.project.title}”?`}
            open={hiding === item.project.id}
            busy={act.isPending}
            onClose={() => setHiding(null)}
            onConfirm={(reason) => {
              act.mutate({ path: `/moderation/reports/${item.project.id}/hide/`, body: { reason } })
              setHiding(null)
            }}
          />
        </div>
      ))}
    </div>
  )
}

function HiddenTab({ invalidate }) {
  const q = useQuery({ queryKey: ["mod", "hidden"], queryFn: () => api("/moderation/hidden/") })
  const act = useAction(invalidate)
  if (q.isLoading) return <CardSkeletons count={2} />
  if (!q.data?.length) return <Empty title="No hidden campaigns">Nothing is currently hidden.</Empty>
  return (
    <div className="mine">
      {q.data.map((project) => (
        <div className="mine-row" key={project.id}>
          <ProjectLine project={project} />
          <div className="mine-actions">
            {project.hidden_reason && <p className="muted">Hidden: {project.hidden_reason}</p>}
            <button type="button" className="btn btn-outline btn-sm" disabled={act.isPending} onClick={() => act.mutate({ path: `/moderation/projects/${project.id}/unhide/` })}>
              Restore
            </button>
          </div>
        </div>
      ))}
    </div>
  )
}

function CommentsTab({ invalidate }) {
  const q = useQuery({ queryKey: ["mod", "comments"], queryFn: () => api("/moderation/comments/") })
  const act = useAction(invalidate)
  if (q.isLoading) return <CardSkeletons count={2} />
  if (!q.data?.length) return <Empty title="No reported comments">Nothing waiting for review.</Empty>
  return (
    <div className="mine">
      {q.data.map((c) => (
        <div className="mod-item" key={c.id}>
          <div className="mine-row">
            <div className="mine-info">
              <div>
                <p>“{c.content}”</p>
                <p className="muted">
                  {c.author?.name} on <Link to={`/campaigns/${c.project.id}`}>{c.project.title}</Link> · {c.pending_reports} report
                  {c.pending_reports === 1 ? "" : "s"}
                </p>
                {c.reasons?.length > 0 && <p className="muted">Reasons: {c.reasons.join("; ")}</p>}
              </div>
            </div>
            <div className="mine-actions">
              <button type="button" className="btn btn-ghost btn-sm" disabled={act.isPending} onClick={() => act.mutate({ path: `/moderation/comments/${c.id}/dismiss/` })}>
                Keep it
              </button>
              <button type="button" className="btn btn-danger btn-sm" disabled={act.isPending} onClick={() => act.mutate({ path: `/moderation/comments/${c.id}/hide/` })}>
                Hide comment
              </button>
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}

export default function Moderation() {
  useTitle("Moderation")
  const queryClient = useQueryClient()
  const [tab, setTab] = useState("featured")
  const summary = useQuery({ queryKey: ["mod", "summary"], queryFn: () => api("/moderation/summary/") })
  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["mod"] })

  return (
    <div className="page wrap">
      <header className="page-head">
        <h1 className="h1">Moderation</h1>
        <p className="lead">Review featured requests, reports and hidden campaigns. Every action is recorded.</p>
      </header>

      <div className="tabs" role="tablist">
        {TABS.map(([key, label, countKey]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            className={`tab ${tab === key ? "is-active" : ""}`}
            onClick={() => setTab(key)}
          >
            {label}
            {summary.data?.[countKey] > 0 && <span className="badge badge-urgent">{summary.data[countKey]}</span>}
          </button>
        ))}
      </div>

      <div className="panel">
        {tab === "featured" && <FeaturedTab invalidate={invalidate} />}
        {tab === "reports" && <ReportsTab invalidate={invalidate} />}
        {tab === "hidden" && <HiddenTab invalidate={invalidate} />}
        {tab === "comments" && <CommentsTab invalidate={invalidate} />}
      </div>
    </div>
  )
}
