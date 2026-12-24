import { useState, useEffect, type FormEvent, type ReactNode } from 'react'
import { Brand, ThemeButton } from './navigation'
import {
  client,
  recovery,
  init,
  session,
  guest,
  standalone,
  consoleUrl,
  demoUrl,
  themeKey,
  profile,
  type Profile,
} from './session'
import { Icon } from './ui'
import './auth.css'

const steps = [
  ['network', 'Route the task'],
  ['search', 'Gather evidence'],
  ['layers', 'Plan the work'],
  ['terminal', 'Generate code'],
  ['check', 'Verify results'],
  ['analytics', 'Deliver the report'],
]
function Path() {
  const [active, select] = useState(3)
  return (
    <section className="journey">
      <div>
        <small>AGENTPULSE　/　EXECUTION PATH</small>
        <h2>
          Pick up where
          <br />
          the run stopped.
        </h2>
        <p>
          Inspect each handoff and reuse successful work when you retry a failed
          step.
        </p>
        <div className="pipeline">
          {steps.map(([icon, title], i) => (
            <button
              type="button"
              key={title}
              aria-label={title}
              aria-pressed={i === active}
              onClick={() => select(i)}
              onMouseEnter={() => select(i)}
            >
              <Icon name={icon} />
            </button>
          ))}
        </div>
        <strong>
          0{active + 1}　{steps[active][1]}
        </strong>
      </div>
    </section>
  )
}

function Password({ login = false }: { login?: boolean }) {
  const [show, toggle] = useState(false)
  return (
    <label>
      {login ? 'Password' : 'New password'}
      <span className="pass-field">
        <input
          name="password"
          autoComplete={login ? 'current-password' : 'new-password'}
          required
          minLength={login ? 1 : 8}
          type={show ? 'text' : 'password'}
          placeholder={login ? 'Enter your password' : 'At least 8 characters'}
        />
        <button
          type="button"
          aria-label={show ? 'Hide password' : 'Show password'}
          onClick={() => toggle(!show)}
        >
          {show ? 'Hide' : 'Show'}
        </button>
      </span>
    </label>
  )
}

async function logout() {
  const { error } = await client!.auth.signOut({ scope: 'local' })
  if (error) throw error
}
const callback = location.origin + '/auth/callback'
function Auth({ failure }: { failure: string }) {
  const reset = recovery && !!session
  const [mode, set] = useState(
    reset
      ? 'reset'
      : location.pathname === '/auth/reset'
        ? 'forgot'
        : location.pathname === '/signup'
          ? 'signup'
          : 'login',
  )
  const [dark, theme] = useState(localStorage.getItem(themeKey()) === 'dark')
  const [busy, wait] = useState(false)
  const [error, fail] = useState(failure)
  const [message, note] = useState('')
  const login = mode === 'login',
    signup = mode === 'signup',
    forgot = mode === 'forgot'
  const title = login
    ? 'Welcome back'
    : signup
      ? 'Create your account'
      : forgot
        ? 'Forgot password?'
        : 'Choose a new password'
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
  }, [dark])
  function change(next: string) {
    set(next)
    fail('')
    note('')
  }
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    const email = String(form.get('email') || '').trim(),
      password = String(form.get('password') || ''),
      name = String(form.get('name') || '').trim()
    wait(true)
    fail('')
    note('')
    try {
      if (!client)
        throw Error(
          'Sign-in needs Supabase configuration. You can still try the demo.',
        )
      const auth = client.auth
      if (signup && !name) throw Error('Enter your full name.')
      const { error } = signup
        ? await auth.signUp({
            email,
            password,
            options: { data: { full_name: name }, emailRedirectTo: callback },
          })
        : login
          ? await auth.signInWithPassword({ email, password })
          : forgot
            ? await auth.resetPasswordForEmail(email, {
                redirectTo: location.origin + '/auth/reset',
              })
            : await auth.updateUser({ password })
      if (error?.status === 429) throw Error('Too many requests. Wait a moment before trying again.')
      if (error && !(signup && error.code === 'user_already_exists')) throw error
      if (forgot || signup)
        note(
          forgot
            ? 'If your account exists, check your email for a reset link. Open it in this browser.'
            : 'Open the verification link in this browser if you receive one. If you already have an account, sign in.',
        )
      if (mode === 'reset' || (login && failure)) location.replace(consoleUrl)
    } catch (e) {
      fail((e as Error).message)
    } finally {
      wait(false)
    }
  }
  async function google() {
    if (!client) {
      fail('Configure Supabase to continue with Google.')
      return
    }
    wait(true)
    try {
      const { error } = await client.auth.signInWithOAuth({
        provider: 'google',
        options: { redirectTo: callback },
      })
      if (error) throw error
    } catch (e) {
      fail((e as Error).message)
      wait(false)
    }
  }
  return (
    <div className="auth-layout">
      <section className="auth-main">
        <header>
          <Brand />
          <ThemeButton
            dark={dark}
            toggle={() => {
              localStorage.setItem(themeKey(), dark ? 'light' : 'dark')
              theme(!dark)
            }}
          />
        </header>
        <form className="account-form" onSubmit={submit} aria-busy={busy}>
          <h1>{title}</h1>
          <p>
            {forgot
              ? 'We’ll send a secure reset link to your email.'
              : reset
                ? 'Use at least eight characters.'
                : login
                  ? 'Sign in to your private workspace.'
                  : 'Start with an empty, private workspace.'}
          </p>
          {(signup || login) && (
            <>
              <button
                className="control"
                type="button"
                disabled={busy}
                onClick={google}
              >
                Continue with Google
              </button>
              <div className="separator">or use email</div>
            </>
          )}
          {signup && (
            <label>
              Full name
              <input name="name" required maxLength={100} autoComplete="name" />
            </label>
          )}
          {!reset && (
            <label>
              Email
              <input
                type="email"
                name="email"
                required
                autoComplete="email"
                placeholder="you@company.com"
              />
            </label>
          )}
          {!forgot && <Password login={login} />}
          {login && (
            <button
              className="link"
              type="button"
              onClick={() => change('forgot')}
            >
              Forgot password?
            </button>
          )}
          {error && (
            <div className="error" role="alert">
              {error}
            </div>
          )}
          {message && <p role="status">{message}</p>}
          <button className="primary" disabled={busy}>
            {busy
              ? 'Working…'
              : login
                ? 'Sign in'
                : signup
                  ? 'Create account'
                  : forgot
                    ? 'Send reset link'
                    : 'Update password'}
          </button>
          {!reset && (
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                failure
                  ? location.assign(login ? '/signup' : '/signin')
                  : change(login ? 'signup' : 'login')
              }
            >
              {login ? 'New to AgentPulse? Get started' : 'Back to sign in'}
            </button>
          )}
          <a className="link" href={demoUrl}>
            Try Interactive Demo ↗
          </a>
        </form>
      </section>
      <Path />
    </div>
  )
}

export function Gate({ children }: { children: (p?: Profile) => ReactNode }) {
  const [ready, set] = useState(false),
    [error, fail] = useState(''),
    [person, save] = useState<Profile>()
  useEffect(() => {
    const path = location.pathname
    if (
      path === '/' &&
      location.hash &&
      location.hash !== '#home' &&
      !location.hash.includes('=')
    ) {
      location.replace('/console' + location.hash)
      return
    }
    if (path === '/signup' || path === '/signin')
      sessionStorage.removeItem('ap-return')
    if (path === '/console' && !guest)
      sessionStorage.setItem('ap-return', location.pathname + location.hash)
    init(() =>
      session
        ? location.pathname === '/auth/reset'
          ? location.replace(consoleUrl)
          : location.reload()
        : location.replace('/'),
    )
      .then(async () => {
        if (!standalone && !guest) {
          if (recovery) return
          const redirect = path.startsWith('/auth/')
          if (
            session &&
            (path === '/auth/callback' ||
              path === '/signup' ||
              path === '/signin')
          ) {
            const dest = sessionStorage.getItem('ap-return')
            location.replace(dest?.startsWith('/console#') ? dest : consoleUrl)
            return
          }
          if (!session && redirect)
            fail(
              'This link expired or was opened in a different browser. Request a fresh link.',
            )
          if (session && path.startsWith('/console')) {
            const p = await profile()
            if (p.dark !== null)
              localStorage.setItem(themeKey(), p.dark ? 'dark' : 'light')
            save(p)
          }
        }
      })
      .catch((e) => {
        if (path === '/' && !session) history.replaceState(null, '', '/signin')
        fail(e.message)
      })
      .finally(() => set(true))
  }, [])
  if (!ready)
    return (
      <div className="gate" role="status">
        Opening AgentPulse…
      </div>
    )
  if (!standalone && !guest && location.pathname !== '/') {
    if (!session || recovery) return <Auth failure={error} />
    if (error)
      return (
        <div className="gate" role="alert">
          {error} <button onClick={() => location.reload()}>Retry</button>{' '}
          <button onClick={logout}>Sign out</button>
        </div>
      )
  }
  return <div key={session?.user.id}>{children(person)}</div>
}

export function Account({
  person,
  onSave,
  toggle,
  start,
}: {
  person: Profile
  onSave: (value: Profile) => void
  toggle: () => void
  start: (action: string) => void
}) {
  const [p, save] = useState(person),
    [open, show] = useState(
      !person.onboarded && !location.hash.replace('#overview', ''),
    )
  const [welcome, intro] = useState(open),
    [message, note] = useState(''),
    [busy, wait] = useState(false)
  const name = p.full_name || session?.user.email || 'Account'
  async function update(change: Partial<Profile>, action?: string) {
    wait(true)
    try {
      const next = await profile(change)
      save(next)
      onSave(next)
      note('Preferences saved.')
      if (action) {
        intro(false)
        show(false)
        note('')
        start(action)
      }
    } catch (e) {
      note((e as Error).message)
    } finally {
      wait(false)
    }
  }
  return (
    <div className="account">
      <button
        aria-label="Profile menu"
        aria-expanded={open}
        className="workspace-icon"
        onClick={() => {
          show(!open)
          note('')
        }}
      >
        {name.slice(0, 2).toUpperCase()}
      </button>
      {open && (
        <div
          className="account-form account-popup"
          onKeyDown={(e) => {
            if (e.key === 'Escape') show(false)
          }}
        >
          {welcome ? (
            <>
              <h2>Welcome to AgentPulse</h2>
              <p>
                Practice with a simulated workflow, inspect each agent’s output and retry a failed step. Real AI runs require owner approval.
              </p>
              {[
                'Explore simulation',
                'Configure providers',
                'Create first workflow',
                'Skip',
              ].map((action) => (
                <button
                  key={action}
                  className="control"
                  disabled={busy}
                  onClick={() => update({ onboarded: true }, action)}
                >
                  {action}
                </button>
              ))}
            </>
          ) : (
            <>
              <strong>{name}</strong>
              <p>{session?.user.email}</p>
              <details>
                <summary>Account settings</summary>
                <form
                  onSubmit={(e) => {
                    e.preventDefault()
                    const f = new FormData(e.currentTarget)
                    if(!String(f.get('name')).trim()){note('Enter your full name.');return}
                    void update({
                      full_name: String(f.get('name')).trim(),
                      provider: String(f.get('provider')),
                    })
                  }}
                >
                  <label>
                    Full name
                    <input
                      name="name"
                      defaultValue={p.full_name}
                      required
                      maxLength={100}
                    />
                  </label>
                  <label>
                    Preferred provider
                    <select name="provider" defaultValue={p.provider}>
                      {[
                        'ollama',
                        'codex',
                        'gemini',
                        'claude',
                        'perplexity',
                        'grok',
                      ].map((v) => (
                        <option key={v}>{v}</option>
                      ))}
                    </select>
                  </label>
                  <button disabled={busy} className="primary">
                    Save preferences
                  </button>
                </form>
              </details>
              <button onClick={toggle}>Appearance · Switch theme</button>
              <details>
                <summary>Security</summary>
                <form
                  onSubmit={async (e) => {
                    e.preventDefault()
                    const form = e.currentTarget
                    wait(true)
                    try {
                      const { error } = await client!.auth.updateUser({
                        password: String(new FormData(form).get('password')),
                      })
                      if (error) throw error
                      form.reset()
                      note('Password updated.')
                    } catch (e) {
                      note((e as Error).message)
                    } finally {
                      wait(false)
                    }
                  }}
                >
                  <Password />
                  <button className="primary" disabled={busy}>
                    Change password
                  </button>
                </form>
              </details>
              <button
                className="control"
                onClick={() => logout().catch((e) => note(e.message))}
              >
                Sign out
              </button>
            </>
          )}
          <div role="status">{message}</div>
        </div>
      )}
    </div>
  )
}
