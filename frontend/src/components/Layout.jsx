import { useEffect, useRef, useState } from "react"
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom"
import { useAuth } from "../lib/auth.jsx"
import { Avatar } from "./ui.jsx"

function Logo() {
  return (
    <Link to="/" className="logo" aria-label="ezwa عزوة, home">
      <span className="logo-latin">ezwa</span>
      <span className="logo-arabic" lang="ar">
        عزوة
      </span>
    </Link>
  )
}

function UserMenu({ user, onLogout }) {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  const { pathname } = useLocation()
  const [lastPath, setLastPath] = useState(pathname)
  if (pathname !== lastPath) {
    // Close the menu on navigation — adjust state during render (no effect needed).
    setLastPath(pathname)
    setOpen(false)
  }
  useEffect(() => {
    if (!open) return
    const close = (e) => !ref.current?.contains(e.target) && setOpen(false)
    const esc = (e) => e.key === "Escape" && setOpen(false)
    document.addEventListener("pointerdown", close)
    document.addEventListener("keydown", esc)
    return () => {
      document.removeEventListener("pointerdown", close)
      document.removeEventListener("keydown", esc)
    }
  }, [open])
  return (
    <div className="menu" ref={ref}>
      <button type="button" className="menu-button" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
        <Avatar person={user} size={32} />
        <span>{user.first_name}</span>
        <span className="sr-only">Account menu</span>
      </button>
      {open && (
        <div className="menu-list">
          <Link to="/dashboard">My campaigns and donations</Link>
          <Link to="/settings">Profile and settings</Link>
          {user.is_staff && <Link to="/moderation">Moderation</Link>}
          <hr />
          <button type="button" onClick={onLogout}>
            Sign out
          </button>
        </div>
      )}
    </div>
  )
}

export function Header() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  return (
    <header className="site-header">
      <div className="wrap header-row">
        <Logo />
        <nav className="main-nav" aria-label="Main">
          <NavLink to="/discover">Discover</NavLink>
          <NavLink to="/find">Find a cause</NavLink>
          <NavLink to="/start">Start a campaign</NavLink>
        </nav>
        <div className="header-end">
          {user ? (
            <UserMenu
              user={user}
              onLogout={async () => {
                await logout()
                navigate("/")
              }}
            />
          ) : (
            user === null && (
              <>
                <Link to="/login" className="btn btn-ghost btn-sm">
                  Sign in
                </Link>
                <Link to="/register" className="btn btn-primary btn-sm">
                  Join Ezwa
                </Link>
              </>
            )
          )}
        </div>
      </div>
    </header>
  )
}

// Each icon is an outline that fills in when its tab is open.
const TABS = [
  ["/", "Home", <path key="i" className="shape" d="M4 10.8 12 4l8 6.8V19a1.5 1.5 0 0 1-1.5 1.5h-3.75V15h-5.5v5.5H5.5A1.5 1.5 0 0 1 4 19z" />],
  [
    "/discover",
    "Discover",
    <g key="i">
      <circle className="shape" cx="12" cy="12" r="8.75" />
      <path className="mark needle" d="m15.6 8.4-2.1 5.1-5.1 2.1 2.1-5.1z" />
    </g>,
  ],
  [
    "/find",
    "Find",
    <g key="i">
      <circle className="shape soft" cx="10.75" cy="10.75" r="6.5" />
      <path d="m15.6 15.6 4.6 4.6" />
    </g>,
  ],
  [
    "/start",
    "Create",
    <g key="i">
      <circle className="shape" cx="12" cy="12" r="8.75" />
      <path className="mark" d="M12 8.25v7.5M8.25 12h7.5" />
    </g>,
  ],
]

/** True while the visitor scrolls down, false again as soon as they scroll up. */
function useScrollingDown() {
  const [down, setDown] = useState(false)
  useEffect(() => {
    let last = window.scrollY
    const onScroll = () => {
      const y = window.scrollY
      if (y < 80) setDown(false)
      else if (Math.abs(y - last) > 8) setDown(y > last)
      else return
      last = y
    }
    window.addEventListener("scroll", onScroll, { passive: true })
    return () => window.removeEventListener("scroll", onScroll)
  }, [])
  return down
}

/** Phones only (see .tab-bar in styles.css): a floating glass bar that replaces the header links. */
export function TabBar() {
  const { pathname } = useLocation()
  const compact = useScrollingDown()
  const current = TABS.findIndex(([to]) => (to === "/" ? pathname === "/" : pathname.startsWith(to)))
  return (
    <nav className={`tab-bar ${compact ? "is-compact" : ""}`} aria-label="Main">
      <span className="tab-bubble" data-on={current >= 0} style={{ "--i": Math.max(0, current) }} aria-hidden="true" />
      {TABS.map(([to, label, icon]) => (
        <NavLink key={to} to={to} end={to === "/"}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            {icon}
          </svg>
          <span className="tab-label">{label}</span>
        </NavLink>
      ))}
    </nav>
  )
}

export function Footer() {
  return (
    <footer className="site-footer">
      <div className="wrap footer-row">
        <div>
          <Logo />
          <p>
            Ezwa means the people who stand behind you. Every campaign here is someone&apos;s ezwa asking for a hand.
          </p>
        </div>
        <nav className="footer-links" aria-label="Footer">
          <Link to="/discover">Discover campaigns</Link>
          <Link to="/start">Start a campaign</Link>
          <Link to="/find">Find a cause</Link>
          <a href="https://github.com/ayaemx/crowdfunding_project-Django">Source code</a>
        </nav>
      </div>
    </footer>
  )
}
