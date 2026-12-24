import { useState } from "react"
import { Link } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { api, ApiError } from "../lib/api.js"
import { campaignPath, date, money } from "../lib/format.js"
import { CardSkeletons, Dialog, Empty, Field, FormError, Progress, useTitle, useToast } from "../components/ui.jsx"

const STATUS_LABEL = {
  upcoming: "Starting soon",
  running: "Running",
  ended: "Ended",
  cancelled: "Cancelled",
  hidden: "Hidden by moderators",
}

function UpdateDialog({ project, open, onClose, onDone }) {
  const toast = useToast()
  const [values, setValues] = useState({ title: "", body: "" })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api(`/projects/${project.id}/updates/`, { method: "POST", body: values })
      toast("Update posted.")
      setValues({ title: "", body: "" })
      onDone()
      onClose()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog open={open} onClose={onClose} title={`Post an update to “${project.title}”`}>
      <form onSubmit={onSubmit} noValidate>
        <FormError error={error} />
        <Field label="Title">
          {(props) => (
            <input {...props} className="input" value={values.title} maxLength={120} onChange={(e) => setValues((v) => ({ ...v, title: e.target.value }))} required />
          )}
        </Field>
        <Field label="What's new?">
          {(props) => (
            <textarea {...props} className="textarea" value={values.body} maxLength={5000} onChange={(e) => setValues((v) => ({ ...v, body: e.target.value }))} required />
          )}
        </Field>
        <div className="dialog-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? "Posting…" : "Post update"}
          </button>
        </div>
      </form>
    </Dialog>
  )
}

function CancelDialog({ project, open, onClose, onDone }) {
  const toast = useToast()
  const [reason, setReason] = useState("")
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function onConfirm(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api(`/projects/${project.id}/cancel/`, { method: "POST", body: { reason } })
      toast("Campaign cancelled.")
      onDone()
      onClose()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog open={open} onClose={onClose} title={`Cancel “${project.title}”?`}>
      <form onSubmit={onConfirm} noValidate>
        <p className="muted">Campaigns can only be cancelled while under 25% funded. Let your backers know why.</p>
        <FormError error={error} />
        <Field label="Reason" optional>
          {(props) => <textarea {...props} className="textarea" value={reason} maxLength={500} onChange={(e) => setReason(e.target.value)} />}
        </Field>
        <div className="dialog-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Keep it running
          </button>
          <button type="submit" className="btn btn-danger" disabled={busy}>
            {busy ? "Cancelling…" : "Cancel campaign"}
          </button>
        </div>
      </form>
    </Dialog>
  )
}

function CampaignRow({ project, onChanged }) {
  const toast = useToast()
  const [dialog, setDialog] = useState(null) // "update" | "cancel" | null
  const v = project.viewer || {}

  const featured = useMutation({
    mutationFn: () => api(`/projects/${project.id}/request-featured/`, { method: "POST", body: {} }),
    onSuccess: () => {
      toast("Featured request sent to moderators.")
      onChanged()
    },
    onError: (err) => toast(err instanceof ApiError ? err.message : "Couldn't send the request."),
  })

  return (
    <div className="mine-row">
      <div className="mine-info">
        <span className={`status-dot status-${project.status}`} aria-hidden="true" />
        <div>
          <h3 className="h3">
            <Link to={campaignPath(project)}>{project.title}</Link>
          </h3>
          <p className="muted">
            {STATUS_LABEL[project.status] || project.status}
            {project.featured_status === "requested" && " · Featured request pending"}
            {project.is_featured && " · Featured"}
          </p>
          <Progress percent={project.funded_percent} />
          <p className="card-money num">
            <strong>{money(project.raised, project.currency)}</strong>{" "}
            <span className="muted">
              of {money(project.target, project.currency)} · {project.backers} backer{project.backers === 1 ? "" : "s"}
            </span>
          </p>
        </div>
      </div>
      <div className="mine-actions">
        {v.can_edit && (
          <Link className="btn btn-outline btn-sm" to={`/campaigns/${project.id}/edit`}>
            Edit
          </Link>
        )}
        {v.can_post_update && (
          <button type="button" className="btn btn-outline btn-sm" onClick={() => setDialog("update")}>
            Post update
          </button>
        )}
        {v.can_request_featured && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => featured.mutate()} disabled={featured.isPending}>
            Request featured
          </button>
        )}
        {v.can_cancel && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setDialog("cancel")}>
            Cancel
          </button>
        )}
      </div>
      <UpdateDialog project={project} open={dialog === "update"} onClose={() => setDialog(null)} onDone={onChanged} />
      <CancelDialog project={project} open={dialog === "cancel"} onClose={() => setDialog(null)} onDone={onChanged} />
    </div>
  )
}

export default function Dashboard() {
  useTitle("My campaigns and donations")
  const queryClient = useQueryClient()
  const mine = useQuery({ queryKey: ["mine"], queryFn: () => api("/projects/mine/") })
  const donations = useQuery({ queryKey: ["my-donations"], queryFn: () => api("/projects/my-donations/") })
  const refetchMine = () => queryClient.invalidateQueries({ queryKey: ["mine"] })

  return (
    <div className="page wrap">
      <header className="page-head">
        <h1 className="h1">Your dashboard</h1>
        <p className="lead">Manage the campaigns you run and the ones you back.</p>
      </header>

      <section className="section" aria-labelledby="my-campaigns">
        <div className="section-head">
          <h2 id="my-campaigns" className="h2">
            My campaigns
          </h2>
          <Link to="/start" className="btn btn-primary btn-sm">
            Start a campaign
          </Link>
        </div>
        {mine.isLoading && <CardSkeletons count={2} />}
        {mine.isError && <Empty title="Couldn't load your campaigns">Check your connection and try again.</Empty>}
        {mine.data?.length === 0 && (
          <Empty title="No campaigns yet" action={<Link to="/start" className="btn btn-primary">Start your first</Link>}>
            When you start a campaign, it shows up here with its progress and tools to manage it.
          </Empty>
        )}
        {mine.data?.length > 0 && (
          <div className="mine">
            {mine.data.map((project) => (
              <CampaignRow key={project.id} project={project} onChanged={refetchMine} />
            ))}
          </div>
        )}
      </section>

      <section className="section" aria-labelledby="my-donations">
        <div className="section-head">
          <h2 id="my-donations" className="h2">
            My donations
          </h2>
          {donations.data?.count > 0 && (
            <p className="num muted">
              {money(donations.data.total)} across {donations.data.count} donation{donations.data.count === 1 ? "" : "s"}
            </p>
          )}
        </div>
        {donations.isLoading && <CardSkeletons count={2} />}
        {donations.data?.count === 0 && (
          <Empty title="No donations yet" action={<Link to="/discover" className="btn btn-primary">Discover campaigns</Link>}>
            Causes you back will appear here.
          </Empty>
        )}
        {donations.data?.items?.length > 0 && (
          <div className="mine">
            {donations.data.items.map((d) => (
              <div className="mine-row" key={d.id}>
                <div className="mine-info">
                  <div>
                    <h3 className="h3">
                      <Link to={`/campaigns/${d.project.id}`}>{d.project.title}</Link>
                    </h3>
                    <p className="muted num">
                      {money(d.amount, d.project.currency)} · {date(d.donation_date)}
                      {d.is_anonymous && " · Anonymous"}
                    </p>
                    {d.message && <p>“{d.message}”</p>}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
