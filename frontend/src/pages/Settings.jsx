import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { api, ApiError, toForm } from "../lib/api.js"
import { useAuth } from "../lib/auth.jsx"
import { Avatar, Dialog, Field, FormError, useTitle, useToast } from "../components/ui.jsx"

const fieldError = (err, name) => err?.fields?.[name]?.[0]

function ProfileForm() {
  const { user, setUser } = useAuth()
  const toast = useToast()
  const [values, setValues] = useState({
    first_name: user.first_name || "",
    last_name: user.last_name || "",
    phone_number: user.phone_number || "",
    country: user.country || "",
    facebook_profile: user.facebook_profile || "",
    birthdate: user.birthdate || "",
  })
  const [picture, setPicture] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (name) => (e) => setValues((v) => ({ ...v, [name]: e.target.value }))

  async function onSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const options = picture
        ? { method: "PATCH", form: toForm({ ...values, profile_picture: picture }) }
        : { method: "PATCH", body: values }
      const updated = await api("/auth/me/", options)
      setUser(updated)
      setPicture(null)
      toast("Profile saved.")
    } catch (err) {
      setError(err instanceof ApiError ? err : new ApiError(0, "error", "Something went wrong. Please try again."))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="panel" onSubmit={onSubmit} noValidate>
      <h2 className="h3">Your profile</h2>
      <FormError error={error && !error.fields ? error.message : null} />
      <div className="mine-row" style={{ alignItems: "center", gap: "1rem", marginBottom: "1.25rem" }}>
        <Avatar person={{ name: user.name, avatar: picture ? URL.createObjectURL(picture) : user.avatar }} size={64} />
        <Field label="Profile photo" optional error={fieldError(error, "profile_picture")}>
          {(props) => (
            <input
              {...props}
              className="input"
              type="file"
              accept="image/*"
              onChange={(e) => setPicture(e.target.files?.[0] || null)}
            />
          )}
        </Field>
      </div>
      <div className="row-2">
        <Field label="First name" error={fieldError(error, "first_name")}>
          {(props) => <input {...props} className="input" value={values.first_name} onChange={set("first_name")} required />}
        </Field>
        <Field label="Last name" error={fieldError(error, "last_name")}>
          {(props) => <input {...props} className="input" value={values.last_name} onChange={set("last_name")} required />}
        </Field>
      </div>
      <Field label="Email" help="Your email is your sign-in and can't be changed here.">
        {(props) => <input {...props} className="input" type="email" value={user.email} disabled readOnly />}
      </Field>
      <Field label="Phone number" optional error={fieldError(error, "phone_number")} help="Egyptian mobile, like 01012345678.">
        {(props) => <input {...props} className="input" type="tel" value={values.phone_number} onChange={set("phone_number")} />}
      </Field>
      <div className="row-2">
        <Field label="Country" optional error={fieldError(error, "country")}>
          {(props) => <input {...props} className="input" value={values.country} onChange={set("country")} />}
        </Field>
        <Field label="Birth date" optional error={fieldError(error, "birthdate")}>
          {(props) => <input {...props} className="input" type="date" value={values.birthdate || ""} onChange={set("birthdate")} />}
        </Field>
      </div>
      <Field label="Facebook profile" optional error={fieldError(error, "facebook_profile")} help="A link starting with https://facebook.com/">
        {(props) => <input {...props} className="input" type="url" value={values.facebook_profile} onChange={set("facebook_profile")} />}
      </Field>
      <div className="panel-actions">
        <button type="submit" className="btn btn-primary" disabled={busy}>
          {busy ? "Saving…" : "Save changes"}
        </button>
      </div>
    </form>
  )
}

function PasswordForm() {
  const toast = useToast()
  const [values, setValues] = useState({ current_password: "", new_password: "" })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (name) => (e) => setValues((v) => ({ ...v, [name]: e.target.value }))

  async function onSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api("/auth/me/password/", { method: "POST", body: values })
      setValues({ current_password: "", new_password: "" })
      toast("Password changed.")
    } catch (err) {
      setError(err instanceof ApiError ? err : new ApiError(0, "error", "Something went wrong. Please try again."))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="panel" onSubmit={onSubmit} noValidate>
      <h2 className="h3">Change password</h2>
      <FormError error={error && !error.fields ? error.message : null} />
      <Field label="Current password" error={fieldError(error, "current_password")}>
        {(props) => (
          <input {...props} className="input" type="password" autoComplete="current-password" value={values.current_password} onChange={set("current_password")} required />
        )}
      </Field>
      <Field label="New password" error={fieldError(error, "new_password")} help="At least 10 characters, and not too common.">
        {(props) => (
          <input {...props} className="input" type="password" autoComplete="new-password" value={values.new_password} onChange={set("new_password")} required />
        )}
      </Field>
      <div className="panel-actions">
        <button type="submit" className="btn btn-primary" disabled={busy}>
          {busy ? "Saving…" : "Change password"}
        </button>
      </div>
    </form>
  )
}

function DangerZone() {
  const { logout } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState("")
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function onDelete(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api("/auth/me/delete/", { method: "POST", body: { password } })
      await logout().catch(() => {})
      navigate("/", { replace: true })
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.")
      setBusy(false)
    }
  }

  return (
    <div className="panel">
      <h2 className="h3">Delete account</h2>
      <p className="muted">
        This permanently removes your account. You can&apos;t delete it while you have active campaigns that already
        have backers.
      </p>
      <div className="panel-actions">
        <button type="button" className="btn btn-danger" onClick={() => setOpen(true)}>
          Delete my account
        </button>
      </div>
      <Dialog open={open} onClose={() => setOpen(false)} title="Delete your account?">
        <form onSubmit={onDelete} noValidate>
          <p className="muted">Enter your password to confirm. This can&apos;t be undone.</p>
          <FormError error={error} />
          <Field label="Password">
            {(props) => (
              <input {...props} className="input" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
            )}
          </Field>
          <div className="dialog-actions">
            <button type="button" className="btn btn-ghost" onClick={() => setOpen(false)}>
              Keep my account
            </button>
            <button type="submit" className="btn btn-danger" disabled={busy || !password}>
              {busy ? "Deleting…" : "Delete permanently"}
            </button>
          </div>
        </form>
      </Dialog>
    </div>
  )
}

export default function Settings() {
  useTitle("Profile and settings")
  return (
    <div className="page wrap narrow">
      <header className="page-head">
        <h1 className="h1">Profile and settings</h1>
        <p className="lead">Manage your account details and security.</p>
      </header>
      <div className="panel-stack">
        <ProfileForm />
        <PasswordForm />
        <DangerZone />
      </div>
    </div>
  )
}
