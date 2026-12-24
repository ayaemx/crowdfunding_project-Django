import { useEffect, useState } from "react"
import { Link, useNavigate, useSearchParams } from "react-router-dom"
import { api, ApiError } from "../lib/api.js"
import { useAuth } from "../lib/auth.jsx"
import { Field, FormError, useTitle } from "../components/ui.jsx"

/** First error message the API returned for a given field, if any. */
const fieldError = (err, name) => err?.fields?.[name]?.[0]

/** Two-column auth layout: a branded indigo panel beside the form card. */
function AuthShell({ title, intro, children }) {
  return (
    <div className="auth">
      <div className="auth-main">
        <div className="auth-card">
          <h1 className="h1">{title}</h1>
          {intro && <p>{intro}</p>}
          {children}
        </div>
      </div>
      <aside className="auth-side">
        <p className="display">Stand behind a cause.</p>
        <p>
          Ezwa (عزوة) means the people who have your back. Create a campaign or back one, and join the people standing
          behind causes across Egypt.
        </p>
        <div className="band" />
      </aside>
    </div>
  )
}

export function Login() {
  useTitle("Sign in")
  const { login } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const next = params.get("next") || "/dashboard"
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [error, setError] = useState(null)
  const [inactive, setInactive] = useState(false)
  const [busy, setBusy] = useState(false)

  async function onSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    setInactive(false)
    try {
      await login(email, password)
      navigate(next, { replace: true })
    } catch (err) {
      if (err instanceof ApiError && err.code === "inactive") setInactive(true)
      else setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell title="Welcome back" intro="Sign in to manage your campaigns and donations.">
      <form onSubmit={onSubmit} noValidate>
        {inactive ? (
          <div className="notice notice-warm" role="alert">
            Your account isn&apos;t activated yet. Check your inbox for our email, or{" "}
            <Link to={`/check-email?email=${encodeURIComponent(email)}`}>get a new link</Link>.
          </div>
        ) : (
          <FormError error={error} />
        )}
        <Field label="Email">
          {(props) => (
            <input
              {...props}
              className="input"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          )}
        </Field>
        <Field label="Password">
          {(props) => (
            <input
              {...props}
              className="input"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          )}
        </Field>
        <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
      <p className="auth-alt">
        <Link to="/forgot-password">Forgot your password?</Link>
      </p>
      <p className="auth-alt">
        New to Ezwa? <Link to="/register">Create an account</Link>
      </p>
    </AuthShell>
  )
}

export function Register() {
  useTitle("Join Ezwa")
  const navigate = useNavigate()
  const [values, setValues] = useState({ first_name: "", last_name: "", email: "", password: "", phone_number: "" })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (name) => (e) => setValues((v) => ({ ...v, [name]: e.target.value }))

  async function onSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api("/auth/register/", { method: "POST", body: values })
      navigate("/check-email", { state: { email: values.email }, replace: true })
    } catch (err) {
      setError(err instanceof ApiError ? err : new ApiError(0, "error", "Something went wrong. Please try again."))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell title="Create your account" intro="It takes a minute. We'll email you a link to confirm it's you.">
      <form onSubmit={onSubmit} noValidate>
        <FormError error={error && !error.fields ? error.message : null} />
        <div className="row-2">
          <Field label="First name" error={fieldError(error, "first_name")}>
            {(props) => (
              <input {...props} className="input" autoComplete="given-name" value={values.first_name} onChange={set("first_name")} required />
            )}
          </Field>
          <Field label="Last name" error={fieldError(error, "last_name")}>
            {(props) => (
              <input {...props} className="input" autoComplete="family-name" value={values.last_name} onChange={set("last_name")} required />
            )}
          </Field>
        </div>
        <Field label="Email" error={fieldError(error, "email")}>
          {(props) => (
            <input {...props} className="input" type="email" autoComplete="email" value={values.email} onChange={set("email")} required />
          )}
        </Field>
        <Field
          label="Password"
          error={fieldError(error, "password")}
          help="At least 10 characters, and not too common."
        >
          {(props) => (
            <input
              {...props}
              className="input"
              type="password"
              autoComplete="new-password"
              value={values.password}
              onChange={set("password")}
              required
            />
          )}
        </Field>
        <Field label="Phone number" optional error={fieldError(error, "phone_number")} help="Egyptian mobile, like 01012345678.">
          {(props) => (
            <input {...props} className="input" type="tel" autoComplete="tel" value={values.phone_number} onChange={set("phone_number")} />
          )}
        </Field>
        <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
          {busy ? "Creating account…" : "Create account"}
        </button>
      </form>
      <p className="auth-alt">
        Already have an account? <Link to="/login">Sign in</Link>
      </p>
    </AuthShell>
  )
}

export function CheckEmail() {
  useTitle("Check your email")
  const [params] = useSearchParams()
  const [email, setEmail] = useState(params.get("email") || "")
  const [state, setState] = useState("idle") // idle | sending | sent
  const [error, setError] = useState(null)

  async function resend(event) {
    event.preventDefault()
    setState("sending")
    setError(null)
    try {
      await api("/auth/activate/resend/", { method: "POST", body: { email } })
      setState("sent")
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.")
      setState("idle")
    }
  }

  return (
    <AuthShell title="Check your inbox" intro="We sent you a link to activate your account. It works once and expires in 24 hours.">
      <div className="notice">Didn&apos;t get it? Check spam, or send it again below.</div>
      <form onSubmit={resend} noValidate>
        <FormError error={error} />
        <Field label="Email">
          {(props) => (
            <input {...props} className="input" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          )}
        </Field>
        <button type="submit" className="btn btn-outline btn-block" disabled={state === "sending" || !email}>
          {state === "sending" ? "Sending…" : state === "sent" ? "Link sent" : "Resend activation link"}
        </button>
      </form>
      <p className="auth-alt">
        <Link to="/login">Back to sign in</Link>
      </p>
    </AuthShell>
  )
}

export function Activate() {
  useTitle("Activating your account")
  const { setUser } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const uid = params.get("uid")
  const token = params.get("token")
  const [state, setState] = useState(uid && token ? "working" : "error") // working | error
  const [message, setMessage] = useState(
    uid && token ? "" : "This activation link is incomplete. Please use the link from your email.",
  )

  useEffect(() => {
    if (!uid || !token) return undefined
    let cancelled = false
    api("/auth/activate/", { method: "POST", body: { uid, token } })
      .then((data) => {
        if (cancelled) return
        setUser(data.user)
        navigate("/dashboard", { replace: true })
      })
      .catch((err) => {
        if (cancelled) return
        setState("error")
        setMessage(err instanceof ApiError ? err.message : "This activation link is invalid or has expired.")
      })
    return () => {
      cancelled = true
    }
  }, [uid, token, setUser, navigate])

  return (
    <AuthShell title={state === "working" ? "Activating your account…" : "Activation link problem"}>
      {state === "working" ? (
        <p aria-busy="true">One moment while we confirm your email.</p>
      ) : (
        <>
          <div className="notice notice-warm" role="alert">
            {message}
          </div>
          <p className="auth-alt">
            <Link to="/check-email">Send a new activation link</Link>
          </p>
        </>
      )}
    </AuthShell>
  )
}

export function ForgotPassword() {
  useTitle("Reset your password")
  const [email, setEmail] = useState("")
  const [state, setState] = useState("idle") // idle | sending | sent
  const [error, setError] = useState(null)

  async function onSubmit(event) {
    event.preventDefault()
    setState("sending")
    setError(null)
    try {
      await api("/auth/password-reset/", { method: "POST", body: { email } })
      setState("sent")
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.")
      setState("idle")
    }
  }

  if (state === "sent") {
    return (
      <AuthShell title="Check your inbox">
        <div className="notice">If an account uses that email, a reset link is on its way. It expires in 24 hours.</div>
        <p className="auth-alt">
          <Link to="/login">Back to sign in</Link>
        </p>
      </AuthShell>
    )
  }

  return (
    <AuthShell title="Reset your password" intro="Enter your email and we'll send you a link to choose a new password.">
      <form onSubmit={onSubmit} noValidate>
        <FormError error={error} />
        <Field label="Email">
          {(props) => (
            <input {...props} className="input" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          )}
        </Field>
        <button type="submit" className="btn btn-primary btn-block" disabled={state === "sending"}>
          {state === "sending" ? "Sending…" : "Send reset link"}
        </button>
      </form>
      <p className="auth-alt">
        <Link to="/login">Back to sign in</Link>
      </p>
    </AuthShell>
  )
}

export function ResetPassword() {
  useTitle("Choose a new password")
  const [params] = useSearchParams()
  const [password, setPassword] = useState("")
  const [state, setState] = useState("idle") // idle | saving | done
  const [error, setError] = useState(null)
  const uid = params.get("uid")
  const token = params.get("token")

  async function onSubmit(event) {
    event.preventDefault()
    setState("saving")
    setError(null)
    try {
      await api("/auth/password-reset/confirm/", { method: "POST", body: { uid, token, password } })
      setState("done")
    } catch (err) {
      setError(err instanceof ApiError ? err : new ApiError(0, "error", "Something went wrong. Please try again."))
      setState("idle")
    }
  }

  if (state === "done") {
    return (
      <AuthShell title="Password updated">
        <div className="notice">Your password has been changed. You can sign in now.</div>
        <p className="auth-alt">
          <Link to="/login">Go to sign in</Link>
        </p>
      </AuthShell>
    )
  }

  if (!uid || !token) {
    return (
      <AuthShell title="Reset link problem">
        <div className="notice notice-warm" role="alert">
          This reset link is incomplete. Please use the link from your email, or request a new one.
        </div>
        <p className="auth-alt">
          <Link to="/forgot-password">Request a new reset link</Link>
        </p>
      </AuthShell>
    )
  }

  return (
    <AuthShell title="Choose a new password">
      <form onSubmit={onSubmit} noValidate>
        <FormError error={error && !error.fields ? error.message : null} />
        <Field label="New password" error={fieldError(error, "password")} help="At least 10 characters, and not too common.">
          {(props) => (
            <input
              {...props}
              className="input"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          )}
        </Field>
        <button type="submit" className="btn btn-primary btn-block" disabled={state === "saving"}>
          {state === "saving" ? "Saving…" : "Set new password"}
        </button>
      </form>
      <p className="auth-alt">
        <Link to="/login">Back to sign in</Link>
      </p>
    </AuthShell>
  )
}
