const egp = new Intl.NumberFormat("en-EG", { maximumFractionDigits: 0 })

export const money = (value, currency = "EGP") => `${egp.format(Number(value || 0))} ${currency}`

export const compact = (value) =>
  new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 }).format(Number(value || 0))

export const date = (iso) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" })

export function timeAgo(iso) {
  const seconds = Math.round((Date.now() - new Date(iso).getTime()) / 1000)
  const rtf = new Intl.RelativeTimeFormat("en", { numeric: "auto" })
  const steps = [
    [60, "second"],
    [60, "minute"],
    [24, "hour"],
    [7, "day"],
    [4.35, "week"],
    [12, "month"],
    [Infinity, "year"],
  ]
  let value = seconds
  for (const [size, unit] of steps) {
    if (Math.abs(value) < size) return rtf.format(-Math.round(value), unit)
    value /= size
  }
  return ""
}

export function daysLeftLabel(project) {
  switch (project.status) {
    case "upcoming":
      return `Starts ${date(project.start_time)}`
    case "ended":
      return "Ended"
    case "cancelled":
      return "Cancelled"
    case "hidden":
      return "Hidden by moderators"
    default:
      if (project.days_left === 0) return "Last day"
      return `${project.days_left} day${project.days_left === 1 ? "" : "s"} left`
  }
}

export const plural = (n, word) => `${compact(n)} ${word}${Number(n) === 1 ? "" : "s"}`

/** Readable address for a campaign. The number is what counts; the words are for people and search engines. */
export const campaignPath = ({ id, slug }) => `/campaigns/${id}${slug ? `-${slug}` : ""}`
