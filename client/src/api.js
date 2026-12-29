export const LOGGED_OUT_EVENT = 'insightify:logged-out'

// Fetch JSON from the backend. If the login has expired, tells App to show the login screen.
export async function fetchJSON(url) {
  const r = await fetch(url)
  if (r.status === 401) window.dispatchEvent(new Event(LOGGED_OUT_EVENT))
  if (!r.ok) throw new Error(`${url}: ${r.status} ${r.statusText}`)
  return r.json()
}
