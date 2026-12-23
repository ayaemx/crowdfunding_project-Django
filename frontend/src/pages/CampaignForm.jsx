import { useMemo, useState } from "react"
import { useNavigate, useParams } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { api, ApiError, toForm } from "../lib/api.js"
import { Field, FormError, useTitle, useToast } from "../components/ui.jsx"

const STEPS = ["Basics", "Story", "Goal & dates", "Photos", "Review"]
const MAX_IMAGES = 5

const isoToLocal = (iso) => {
  if (!iso) return ""
  const d = new Date(iso)
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}
const localToISO = (s) => (s ? new Date(s).toISOString() : "")
const fieldError = (err, name) => err?.fields?.[name]?.[0]

// Which wizard step a given server field lives on, so we can jump to the first error.
const FIELD_STEP = { title: 0, category: 0, summary: 0, details: 1, total_target: 2, start_time: 2, end_time: 2, images: 3 }

function Coach({ values, onApply }) {
  const toast = useToast()
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)

  async function run() {
    setBusy(true)
    try {
      const data = await api("/assistant/coach/", {
        method: "POST",
        body: { title: values.title, category: values.category, goal: values.total_target || null, story: values.details, lang: "en" },
      })
      setResult(data)
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "The assistant is unavailable right now.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="coach">
      <div className="coach-head">
        <div>
          <h3 className="h3">Campaign assistant</h3>
          <p className="muted">Get honest feedback on your draft. Nothing changes unless you apply it.</p>
        </div>
        <button type="button" className="btn btn-outline btn-sm" onClick={run} disabled={busy || values.details.length < 30}>
          {busy ? "Thinking…" : "Review my draft"}
        </button>
      </div>
      {result && (
        <div className="coach-result">
          {result.source === "rules" && <p className="muted">Quick checklist (the AI assistant is offline, so these are rule-based tips):</p>}
          {result.title_ideas?.length > 0 && (
            <>
              <h4>Title ideas</h4>
              <ul>
                {result.title_ideas.map((t) => (
                  <li key={t}>
                    <button type="button" className="link link-button" onClick={() => onApply("title", t)}>
                      {t}
                    </button>
                  </li>
                ))}
              </ul>
            </>
          )}
          {result.summary && (
            <p>
              <strong>Suggested summary:</strong> {result.summary}{" "}
              <button type="button" className="link link-button" onClick={() => onApply("summary", result.summary)}>
                Use it
              </button>
            </p>
          )}
          {result.strengths?.length > 0 && (
            <>
              <h4>What works</h4>
              <ul>{result.strengths.map((s) => <li key={s}>{s}</li>)}</ul>
            </>
          )}
          {result.missing?.length > 0 && (
            <>
              <h4>Donors will also want to know</h4>
              <ul>{result.missing.map((m) => <li key={m}>{m}</li>)}</ul>
            </>
          )}
          {result.improved_story && (
            <div className="coach-story">
              <h4>A tighter version of your story</h4>
              <p style={{ whiteSpace: "pre-wrap" }}>{result.improved_story}</p>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => onApply("details", result.improved_story)}>
                Replace my story with this
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

export default function CampaignForm() {
  const { id } = useParams()
  const editing = Boolean(id)
  useTitle(editing ? "Edit campaign" : "Start a campaign")
  const navigate = useNavigate()
  const toast = useToast()

  const categories = useQuery({ queryKey: ["categories"], queryFn: () => api("/categories/") })
  const existing = useQuery({ queryKey: ["project", id], queryFn: () => api(`/projects/${id}/`), enabled: editing })

  const [step, setStep] = useState(0)
  const [values, setValues] = useState({
    title: "", summary: "", details: "", category: "", total_target: "", currency: "EGP", start_time: "", end_time: "",
  })
  const [tagsText, setTagsText] = useState("")
  const [newImages, setNewImages] = useState([])
  const [existingPictures, setExistingPictures] = useState([])
  const [removeIds, setRemoveIds] = useState([])
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [original, setOriginal] = useState({ start_time: "", end_time: "" })
  const [hydratedFor, setHydratedFor] = useState(null)

  // Prefill from the loaded campaign exactly once — a guarded state update during
  // render (React's recommended alternative to an effect for deriving from data).
  const loaded = existing.data
  if (editing && loaded && hydratedFor !== loaded.id && !(loaded.viewer && !loaded.viewer.can_edit)) {
    const start = isoToLocal(loaded.start_time)
    const end = isoToLocal(loaded.end_time)
    setOriginal({ start_time: start, end_time: end })
    setHydratedFor(loaded.id)
    setValues({
      title: loaded.title || "", summary: loaded.summary || "", details: loaded.details || "",
      category: loaded.category?.slug || "", total_target: String(loaded.target || ""), currency: loaded.currency || "EGP",
      start_time: start, end_time: end,
    })
    setTagsText((loaded.tags || []).join(", "))
    setExistingPictures(loaded.pictures || [])
  }

  const set = (name) => (e) => setValues((v) => ({ ...v, [name]: e.target.value }))
  const applyCoach = (name, text) => {
    setValues((v) => ({ ...v, [name]: text }))
    toast("Applied.")
  }

  const tags = useMemo(
    () => [...new Set(tagsText.split(",").map((t) => t.trim()).filter(Boolean))].slice(0, 5),
    [tagsText],
  )

  function pickImages(fileList) {
    const chosen = Array.from(fileList || [])
    const room = MAX_IMAGES - (existingPictures.length - removeIds.length)
    setNewImages((prev) => [...prev, ...chosen].slice(0, Math.max(0, room)))
  }

  async function onSubmit(event) {
    event.preventDefault()
    if (step < STEPS.length - 1) return
    setBusy(true)
    setError(null)
    try {
      const payload = {
        title: values.title,
        summary: values.summary,
        details: values.details,
        category: values.category,
        total_target: values.total_target,
        currency: values.currency || "EGP",
        tags,
      }
      // Only send dates that actually changed, so an unchanged running campaign isn't rejected.
      if (!editing || values.start_time !== original.start_time) payload.start_time = localToISO(values.start_time)
      if (!editing || values.end_time !== original.end_time) payload.end_time = localToISO(values.end_time)
      if (newImages.length) payload.images = newImages
      if (editing && removeIds.length) payload.remove_images = removeIds

      const path = editing ? `/projects/${id}/` : "/projects/"
      const method = editing ? "PATCH" : "POST"
      const project = await api(path, { method, form: toForm(payload) })
      toast(editing ? "Campaign updated." : "Campaign created.")
      navigate(`/campaigns/${project.id}`, { replace: true })
    } catch (err) {
      const e = err instanceof ApiError ? err : new ApiError(0, "error", "Something went wrong. Please try again.")
      setError(e)
      // Jump to the step holding the first field error.
      const firstField = e.fields && Object.keys(e.fields)[0]
      if (firstField && firstField in FIELD_STEP) setStep(FIELD_STEP[firstField])
    } finally {
      setBusy(false)
    }
  }

  if (editing && existing.isLoading) return <div className="page wrap" aria-busy="true" />
  if (editing && existing.data?.viewer && !existing.data.viewer.can_edit) {
    return (
      <div className="page wrap narrow">
        <div className="notice notice-warm">This campaign can&apos;t be edited anymore (it may have ended, been cancelled or hidden).</div>
      </div>
    )
  }

  const liveImageCount = existingPictures.length - removeIds.length + newImages.length

  return (
    <div className="page wrap narrow">
      <header className="page-head">
        <h1 className="h1">{editing ? "Edit your campaign" : "Start a campaign"}</h1>
        <ol className="wizard-steps">
          {STEPS.map((label, i) => (
            <li key={label} aria-current={i === step ? "step" : undefined} className={`${i === step ? "is-active" : ""} ${i < step ? "is-done" : ""}`}>
              {label}
            </li>
          ))}
        </ol>
      </header>

      <form className="wizard" onSubmit={onSubmit} noValidate>
        {error && !error.fields && <FormError error={error.message} />}

        {step === 0 && (
          <div className="wizard-panel">
            <Field label="Campaign title" error={fieldError(error, "title")} help="Say who is helped and how, in a few words.">
              {(props) => <input {...props} className="input" value={values.title} maxLength={120} onChange={set("title")} required />}
            </Field>
            <Field label="Cause" error={fieldError(error, "category")}>
              {(props) => (
                <select {...props} className="select" value={values.category} onChange={set("category")} required>
                  <option value="">Choose a cause…</option>
                  {categories.data?.map((c) => (
                    <option key={c.slug} value={c.slug}>
                      {c.name}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field label="One-line summary" optional error={fieldError(error, "summary")} help="Up to 160 characters, shown on the campaign card.">
              {(props) => <input {...props} className="input" value={values.summary} maxLength={160} onChange={set("summary")} />}
            </Field>
            <Field label="Tags" optional help="Up to 5, separated by commas.">
              {(props) => <input {...props} className="input" value={tagsText} onChange={(e) => setTagsText(e.target.value)} placeholder="education, upper egypt, school" />}
            </Field>
          </div>
        )}

        {step === 1 && (
          <div className="wizard-panel">
            <Field label="Your story" error={fieldError(error, "details")} help="At least 100 characters. Who are you helping, what it costs, and when.">
              {(props) => <textarea {...props} className="textarea" style={{ minHeight: 240 }} value={values.details} maxLength={10000} onChange={set("details")} required />}
            </Field>
            <Coach values={values} onApply={applyCoach} />
          </div>
        )}

        {step === 2 && (
          <div className="wizard-panel">
            <Field label="Goal (EGP)" error={fieldError(error, "total_target")} help="Between 500 and 10,000,000 EGP.">
              {(props) => <input {...props} className="input" type="number" min="500" max="10000000" value={values.total_target} onChange={set("total_target")} required />}
            </Field>
            <div className="row-2">
              <Field label="Starts" error={fieldError(error, "start_time")} help={editing ? "Can't change once the campaign has started." : "Within the next 90 days."}>
                {(props) => <input {...props} className="input" type="datetime-local" value={values.start_time} onChange={set("start_time")} required />}
              </Field>
              <Field label="Ends" error={fieldError(error, "end_time")} help="Runs for 7 to 180 days.">
                {(props) => <input {...props} className="input" type="datetime-local" value={values.end_time} onChange={set("end_time")} required />}
              </Field>
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="wizard-panel">
            <Field label="Photos" error={fieldError(error, "images")} help={`Up to ${MAX_IMAGES}. The first one is the cover. ${editing ? "" : "At least one is required."}`}>
              {(props) => (
                <input {...props} className="input" type="file" accept="image/*" multiple disabled={liveImageCount >= MAX_IMAGES} onChange={(e) => pickImages(e.target.files)} />
              )}
            </Field>
            {existingPictures.length > 0 && (
              <div className="thumbs">
                {existingPictures.map((p) => {
                  const removed = removeIds.includes(p.id)
                  return (
                    <div key={p.id} className={`thumb ${removed ? "is-removed" : ""}`}>
                      <img src={p.url} alt="" />
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => setRemoveIds((ids) => (removed ? ids.filter((x) => x !== p.id) : [...ids, p.id]))}
                      >
                        {removed ? "Keep" : "Remove"}
                      </button>
                    </div>
                  )
                })}
              </div>
            )}
            {newImages.length > 0 && (
              <div className="thumbs">
                {newImages.map((file, i) => (
                  <div key={i} className="thumb">
                    <img src={URL.createObjectURL(file)} alt="" />
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => setNewImages((imgs) => imgs.filter((_, idx) => idx !== i))}>
                      Remove
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {step === 4 && (
          <div className="wizard-panel">
            <h2 className="h3">Review</h2>
            <dl className="panel-of">
              <div><dt>Title</dt><dd>{values.title || "—"}</dd></div>
              <div><dt>Cause</dt><dd>{categories.data?.find((c) => c.slug === values.category)?.name || "—"}</dd></div>
              <div><dt>Goal</dt><dd>{values.total_target ? `${values.total_target} EGP` : "—"}</dd></div>
              <div><dt>Runs</dt><dd>{values.start_time && values.end_time ? `${values.start_time.replace("T", " ")} → ${values.end_time.replace("T", " ")}` : "—"}</dd></div>
              <div><dt>Tags</dt><dd>{tags.length ? tags.join(", ") : "—"}</dd></div>
              <div><dt>Photos</dt><dd>{liveImageCount}</dd></div>
            </dl>
            <p className="muted">Check the details above, then publish. You can edit most things later while the campaign is upcoming or running.</p>
          </div>
        )}

        <div className="wizard-nav">
          <button type="button" className="btn btn-ghost" disabled={step === 0} onClick={() => setStep((s) => s - 1)}>
            Back
          </button>
          {/* The keys stop React from turning "Next" into a submit button mid-click,
              which would publish the campaign without showing the review. */}
          {step < STEPS.length - 1 ? (
            <button key="next" type="button" className="btn btn-primary" onClick={() => setStep((s) => s + 1)}>
              Next
            </button>
          ) : (
            <button key="publish" type="submit" className="btn btn-primary" disabled={busy}>
              {busy ? "Publishing…" : editing ? "Save changes" : "Publish campaign"}
            </button>
          )}
        </div>
      </form>
    </div>
  )
}
