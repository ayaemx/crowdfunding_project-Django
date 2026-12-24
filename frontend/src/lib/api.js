// All calls go to our own origin. The session lives in an HttpOnly cookie that
// JavaScript cannot read; writes carry Django's CSRF token from its cookie.

export class ApiError extends Error {
  constructor(status, code, message, fields) {
    super(message)
    this.status = status
    this.code = code
    this.fields = fields || {}
  }
}

function csrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)
  return match ? decodeURIComponent(match[1]) : ""
}

export async function api(path, { method = "GET", body, form, headers: extra } = {}) {
  const headers = { Accept: "application/json", ...extra }
  let payload
  if (form) {
    payload = form // FormData: the browser sets the multipart boundary
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json"
    payload = JSON.stringify(body)
  }
  if (method !== "GET") headers["X-CSRFToken"] = csrfToken()

  let res
  try {
    res = await fetch(`/api${path}`, { method, headers, body: payload, credentials: "same-origin" })
  } catch {
    throw new ApiError(0, "network", "You seem to be offline. Check your connection and try again.")
  }
  if (res.status === 204) return null
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const err = data.error || {}
    throw new ApiError(res.status, err.code || "error", err.message || "Something went wrong. Please try again.", err.fields)
  }
  return data
}

/** Build FormData from a plain object; arrays become repeated keys (tags, images). */
export function toForm(values) {
  const form = new FormData()
  for (const [key, value] of Object.entries(values)) {
    if (value === undefined || value === null) continue
    if (Array.isArray(value)) value.forEach((item) => form.append(key, item))
    else form.append(key, value)
  }
  return form
}
