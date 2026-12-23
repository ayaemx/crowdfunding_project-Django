import { useEffect, useRef, useState } from "react"
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom"
import { useAuth } from "../lib/auth.jsx"
import { Avatar } from "./ui.jsx"

function Logo() {
  return (
    <Link to="/" className="logo" aria-label="Ezwa, home">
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

export function Footer() {
  return (
    <footer className="site-footer">
      <div className="band" />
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
