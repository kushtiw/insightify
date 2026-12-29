const ERRORS = {
  cancelled: 'Login was cancelled.',
  expired: 'That login attempt expired. Please try again.',
  not_allowed: 'Your Spotify account isn’t on Insightify’s guest list yet. Ask the owner to add you.',
  failed: 'Spotify couldn’t log you in. Please try again.',
}

export default function Login() {
  const code = new URLSearchParams(window.location.search).get('login_error')

  return (
    <main className="login">
      <h1 className="login-logo">Insightify</h1>
      <p className="login-tagline">See your top tracks, top artists and when you listen most.</p>
      {code && <p className="login-error" role="alert">{ERRORS[code] || ERRORS.failed}</p>}
      <a className="login-button" href="/api/auth/login">Log in with Spotify</a>
      <p className="login-note">
        Insightify can see what you listen to, but can’t change anything in your account.
        It saves your plays to build your history.
      </p>
    </main>
  )
}
