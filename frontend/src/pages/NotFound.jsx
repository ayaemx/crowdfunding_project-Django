import { Link } from "react-router-dom"
import { Empty, useTitle } from "../components/ui.jsx"

export default function NotFound() {
  useTitle("Page not found")
  return (
    <div className="page wrap">
      <Empty
        title="We couldn't find that page"
        action={
          <Link to="/discover" className="btn btn-primary">
            Browse campaigns
          </Link>
        }
      >
        The link may be old, or the campaign may have been removed.
      </Empty>
    </div>
  )
}
