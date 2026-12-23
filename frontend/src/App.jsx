import { useEffect } from "react"
import { Navigate, Route, Routes, useLocation } from "react-router-dom"
import Intro from "./components/Intro.jsx"
import { Footer, Header, TabBar } from "./components/Layout.jsx"
import { useAuth } from "./lib/auth.jsx"
import Home from "./pages/Home.jsx"
import Discover from "./pages/Discover.jsx"
import Campaign from "./pages/Campaign.jsx"
import CampaignForm from "./pages/CampaignForm.jsx"
import Dashboard from "./pages/Dashboard.jsx"
import Settings from "./pages/Settings.jsx"
import Find from "./pages/Find.jsx"
import Moderation from "./pages/Moderation.jsx"
import NotFound from "./pages/NotFound.jsx"
import { Activate, CheckEmail, ForgotPassword, Login, Register, ResetPassword } from "./pages/Auth.jsx"

function RequireAuth({ children, staff = false }) {
  const { user, ready } = useAuth()
  const location = useLocation()
  if (!ready) return <div className="page wrap" aria-busy="true" />
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`} replace />
  if (staff && !user.is_staff) return <NotFound />
  return children
}

export default function App() {
  const { pathname } = useLocation()
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  return (
    <>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <Intro />
      <Header />
      <main id="main" tabIndex={-1}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/discover" element={<Discover />} />
          <Route path="/find" element={<Find />} />
          <Route path="/campaigns/:id" element={<Campaign />} />
          <Route path="/start" element={<RequireAuth><CampaignForm /></RequireAuth>} />
          <Route path="/campaigns/:id/edit" element={<RequireAuth><CampaignForm /></RequireAuth>} />
          <Route path="/dashboard" element={<RequireAuth><Dashboard /></RequireAuth>} />
          <Route path="/settings" element={<RequireAuth><Settings /></RequireAuth>} />
          <Route path="/moderation" element={<RequireAuth staff><Moderation /></RequireAuth>} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/check-email" element={<CheckEmail />} />
          <Route path="/activate" element={<Activate />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </main>
      <Footer />
      <TabBar />
    </>
  )
}
