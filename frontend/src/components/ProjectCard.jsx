import { Link } from "react-router-dom"
import { campaignPath, compact, daysLeftLabel, money } from "../lib/format.js"
import Cover from "./Cover.jsx"
import { Progress } from "./ui.jsx"

export function Badges({ project }) {
  const badges = []
  if (project.funded_percent >= 100) badges.push(["Funded", "badge-funded"])
  else if (project.status === "running" && project.days_left <= 3) badges.push(["Ending soon", "badge-urgent"])
  if (project.is_featured) badges.push(["Featured", "badge-featured"])
  if (project.status === "upcoming") badges.push(["Starting soon", "badge-quiet"])
  if (project.status === "ended" || project.status === "cancelled") badges.push([daysLeftLabel(project), "badge-quiet"])
  if (!badges.length) return null
  return (
    <div className="card-badges">
      {badges.slice(0, 2).map(([text, cls]) => (
        <span key={text} className={`badge ${cls}`}>
          {text}
        </span>
      ))}
    </div>
  )
}

export default function ProjectCard({ project, wide = false, first = false, reason }) {
  return (
    <article className={`card ${wide ? "card-wide" : ""}`}>
      <div className="card-media">
        <Cover src={project.image} category={project.category} loading={first ? "eager" : "lazy"} fetchPriority={first ? "high" : undefined} width="800" height="600" />
        <Badges project={project} />
      </div>
      <div className="card-body">
        {project.category && <p className="card-category">{project.category.name}</p>}
        <h3 className="card-title">
          <Link to={campaignPath(project)}>{project.title}</Link>
        </h3>
        <p className="card-summary">{project.summary}</p>
        {reason && <p className="card-reason">{reason}</p>}
        <Progress percent={project.funded_percent} />
        <div className="card-money num">
          <span>
            <strong>{money(project.raised, project.currency)}</strong>{" "}
            <span className="muted">raised</span>
          </span>
          <span className="muted">{Math.round(project.funded_percent)}%</span>
        </div>
        <div className="card-foot">
          <span>
            {compact(project.backers)} backer{project.backers === 1 ? "" : "s"}
          </span>
          <span>{daysLeftLabel(project)}</span>
        </div>
      </div>
    </article>
  )
}
