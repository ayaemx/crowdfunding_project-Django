import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { BrowserRouter } from "react-router-dom"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import "@fontsource-variable/alexandria"
import "@fontsource/reem-kufi/700.css"
import "./styles.css"
import App from "./App.jsx"
import { AuthProvider } from "./lib/auth.jsx"
import { ToastProvider } from "./components/ui.jsx"

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 30_000, retry: 1, refetchOnWindowFocus: false } },
})

// A tab left open across a deploy asks for files of the old build. Load the new one, once.
window.addEventListener("vite:preloadError", (event) => {
  try {
    const last = Number(sessionStorage.getItem("ezwa:reloaded") || 0)
    if (Date.now() - last < 60_000) return
    sessionStorage.setItem("ezwa:reloaded", String(Date.now()))
  } catch {
    return
  }
  event.preventDefault()
  window.location.reload()
})

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <ToastProvider>
            <App />
          </ToastProvider>
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
