import { useState } from "react"

const COVERS = import.meta.glob("../assets/covers/*.webp", { eager: true, import: "default", query: "?url" })
const coverFor = (slug) => COVERS[`../assets/covers/${slug}.webp`] || COVERS["../assets/covers/community.webp"]

/** A campaign photo. If it's missing or can't load, an illustration of its cause takes its place. */
export default function Cover({ src, category, alt = "", ...rest }) {
  const [failed, setFailed] = useState(null)
  const missing = !src || failed === src
  return <img {...rest} src={missing ? coverFor(category?.slug) : src} alt={alt} onError={() => !missing && setFailed(src)} />
}
