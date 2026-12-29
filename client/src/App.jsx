import { useEffect, useState } from 'react'
import './App.css'
import { fetchJSON, LOGGED_OUT_EVENT } from './api'
import Dashboard from './components/Dashboard'
import Login from './components/Login'

export default function App() {
  const [status, setStatus] = useState('loading') // loading | in | out | error
  const [user, setUser] = useState(null)

  useEffect(() => {
    const onLoggedOut = () => { setUser(null); setStatus('out') }
    window.addEventListener(LOGGED_OUT_EVENT, onLoggedOut)

    fetchJSON('/api/me')
      .then(u => { setUser(u); setStatus('in') })
      .catch(() => setStatus(s => (s === 'out' ? s : 'error')))

    return () => window.removeEventListener(LOGGED_OUT_EVENT, onLoggedOut)
  }, [])

  async function logOut() {
    const r = await fetch('/api/auth/logout', { method: 'POST' }).catch(() => null)
    if (r?.ok) { setUser(null); setStatus('out') }
  }

  async function deleteData() {
    const sure = window.confirm(
      'Delete your Insightify account and all your saved listening history? This can’t be undone. Your Spotify account isn’t affected.',
    )
    if (!sure) return
    const r = await fetch('/api/account/delete', { method: 'POST' }).catch(() => null)
    if (r?.ok || r?.status === 401) { setUser(null); setStatus('out') }
    else window.alert('Your data couldn’t be deleted. Please try again.')
  }

  if (status === 'loading') return <p className="page-message">Loading…</p>
  if (status === 'error') {
    return (
      <div className="page-message">
        <p>Couldn’t reach Insightify. Check that the server is running.</p>
        <button className="nav-button" onClick={() => window.location.reload()}>Try again</button>
      </div>
    )
  }
  if (status === 'out') return <Login />

  return (
    <>
      <nav>
        <div className="nav-inner">
          <span className="logo">Insightify</span>
          <div className="nav-user">
            <div className="user-pill">
              {user.images?.[0]?.url && <img src={user.images[0].url} alt="" />}
              <span>{user.display_name || user.id}</span>
            </div>
            <button className="nav-button" onClick={logOut}>Log out</button>
          </div>
        </div>
      </nav>
      <main>
        <Dashboard />
      </main>
      <footer>
        <p>Insightify saves your plays every hour to build your history, even while you’re logged out.</p>
        <button className="link-button" onClick={deleteData}>Delete my data</button>
      </footer>
    </>
  )
}
