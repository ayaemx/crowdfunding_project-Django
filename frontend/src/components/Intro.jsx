import { useEffect, useRef, useState } from "react"
import body from "../assets/intro-body.webp"
import hand from "../assets/intro-hand.webp"
import head from "../assets/intro-head.webp"
import sleeve from "../assets/intro-sleeve.webp"

const SEEN_KEY = "ezwa:intro"
const LENGTH_MS = 5000 // keep in step with the .intro animations in styles.css
const ARABIC = "مرحبًا بيكم في عزوة"
const ENGLISH = "Welcome to Ezwa"

function shouldPlay() {
  // Only when a visit starts on the home page: links to a campaign or from an email open straight away.
  if (window.location.pathname !== "/") return false
  if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return false
  try {
    return !sessionStorage.getItem(SEEN_KEY)
  } catch {
    return false
  }
}

/** The grandmother of the family lays a hand on her heart in welcome, once per visit, while the page loads underneath. */
export default function Intro() {
  const [visible, setVisible] = useState(shouldPlay)
  const [ready, setReady] = useState(false)
  const [typed, setTyped] = useState(0)
  const stage = useRef(null)

  useEffect(() => {
    if (!visible) return
    try {
      sessionStorage.setItem(SEEN_KEY, "1")
    } catch {
      /* private mode: it may play again, which is harmless */
    }
    const done = () => setVisible(false)
    const { overflow } = document.body.style
    document.body.style.overflow = "hidden"
    window.addEventListener("keydown", done)
    // Start once she can be seen, but never keep anyone waiting on a slow connection.
    let live = true
    const start = () => live && setReady(true)
    const pictures = [...stage.current.querySelectorAll("img")].map((img) => img.decode().catch(() => {}))
    Promise.all(pictures).then(start)
    const patience = setTimeout(start, 1500)
    return () => {
      live = false
      clearTimeout(patience)
      window.removeEventListener("keydown", done)
      document.body.style.overflow = overflow
    }
  }, [visible])

  useEffect(() => {
    if (!ready || !visible) return
    let typing
    const begin = setTimeout(() => {
      typing = setInterval(() => setTyped((n) => n + 1), 48)
    }, 1000)
    const end = setTimeout(() => setVisible(false), LENGTH_MS)
    return () => {
      clearTimeout(begin)
      clearInterval(typing)
      clearTimeout(end)
    }
  }, [ready, visible])

  if (!visible) return null
  const latin = Math.max(0, typed - ARABIC.length - 4)
  return (
    // Decoration only, so screen readers go straight to the page. A click or any key skips it.
    <div className={`intro ${ready ? "is-playing" : ""}`} aria-hidden="true" onClick={() => setVisible(false)}>
      <div className="intro-words">
        <p className="intro-mark" dir="ltr">
          <span className="intro-latin">
            {"ezwa".split("").map((letter, i) => (
              <span key={i} style={{ "--n": i }}>
                {letter}
              </span>
            ))}
          </span>
          {/* Arabic letters join up, so the word arrives whole */}
          <span className="intro-arabic" style={{ "--n": 5 }}>
            عزوة
          </span>
        </p>
        <p className="intro-hello" dir="rtl">
          {ARABIC.slice(0, typed)}
          {typed <= ARABIC.length && <span className="caret" />}
        </p>
        <p className="intro-hello intro-hello-en" dir="ltr">
          {ENGLISH.slice(0, latin)}
          {typed > ARABIC.length && <span className="caret" />}
        </p>
      </div>
      <div className="intro-grandma" ref={stage}>
        <div className="intro-breath">
          <img className="intro-body" src={body} alt="" />
          <img className="intro-head" src={head} alt="" />
          <div className="intro-arm">
            <img className="intro-hand" src={hand} alt="" />
            <img src={sleeve} alt="" />
          </div>
        </div>
      </div>
      <p className="intro-by">Created by Aya Emad</p>
    </div>
  )
}
