import type { Session, SupabaseClient } from '@supabase/supabase-js'

export let client: SupabaseClient | undefined
export let standalone = false
export let session: Session | null = null
export const guest =
  typeof location !== 'undefined' &&
  location.pathname.startsWith('/console') &&
  new URLSearchParams(location.search).has('demo')
export const consoleUrl = '/console#overview'
export const demoUrl = '/console?demo#network/showcase'
export const themeKey = () =>
  'ap-theme' + (standalone ? '' : ':' + (session?.user.id || 'guest'))
export const envKey = () =>
  'agentpulse-env' + (standalone ? '' : ':' + (session?.user.id || 'guest'))
export const inDemo = () =>
  !standalone && (guest || sessionStorage.getItem(envKey()) === 'demo')

export let recovery = false
const expired =
  'This link expired or was already used. Request a new link and use the latest email.'

export class ConfigurationError extends Error {}

async function loadConfiguration() {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), 15000)
  try {
    const response = await fetch('/api/config', { signal: controller.signal })
    if (response.ok) {
      const config = await response.json()
      if (typeof config?.standalone === 'boolean' &&
          (config.standalone || (typeof config.url === 'string' && typeof config.key === 'string')))
        return config
    }
  } catch {
    // Never show a raw network error or response body on the login page.
  } finally {
    window.clearTimeout(timer)
  }
  throw new ConfigurationError('Could not load Tracevilo. Check your connection and try again.')
}

export async function init(update: () => void) {
  const config = await loadConfiguration()
  standalone = config.standalone
  if (!standalone && config.url && config.key) {
    // Keep the existing Supabase storage namespace. Public pages without a
    // session do not need the SDK. Always process callback URLs.
    const storageKey = 'sb-' + new URL(config.url).hostname.split('.')[0] + '-auth-token'
    if ((guest || (location.pathname === '/' && !location.search && !location.hash))
        && !localStorage.getItem(storageKey)) {
      const sync = (e: StorageEvent) => {
        if (e.key === storageKey && e.newValue) location.reload()
      }
      window.addEventListener('storage', sync)
      return
    }
    const { createClient } = await import('@supabase/supabase-js')
    const sdk = (client = createClient(config.url, config.key, {
      auth: {
        storageKey,
        flowType: 'pkce',
        persistSession: true,
        autoRefreshToken: true,
        detectSessionInUrl: false,
      },
    }))
    const { error } = await sdk.auth.initialize()
    if (error) throw error
    // Own the callback exactly once. Never use a previously cached session
    // as proof that a recovery link succeeded.
    const url = new URL(location.href)
    const fragment = new URLSearchParams(url.hash.slice(1))
    const param = (key: string) =>
      url.searchParams.get(key) || fragment.get(key)
    const code = url.searchParams.get('code')
    const hash = param('token_hash')
    const resetPath = url.pathname === '/auth/reset'
    if (code || hash || param('error') || param('error_code') || resetPath) {
      try {
        if (param('error') || param('error_code')) throw Error(expired)
        if (hash && param('type') === 'recovery' && resetPath) {
          const result = await sdk.auth.verifyOtp({
            type: 'recovery',
            token_hash: hash,
          })
          if (result.error || !result.data.session) throw Error(expired)
          recovery = true
        } else if (code) {
          const {
            data: { subscription },
          } = sdk.auth.onAuthStateChange((event) => {
            if (event === 'PASSWORD_RECOVERY') recovery = true
          })
          const result = await sdk.auth
            .exchangeCodeForSession(code)
            .finally(() => subscription.unsubscribe())
          if (result.error) {
            if (/verifier|pkce/i.test(result.error.message)) {
              throw Error(
                'This browser is missing the original verifier. Request a new link here and open it in this same browser profile.',
              )
            }
            throw Error(expired)
          }
          if (resetPath && !recovery) throw Error(expired)
        } else throw Error(expired)
      } finally {
        history.replaceState(null, '', recovery ? '/auth/reset' : url.pathname)
      }
    }
    session = (await sdk.auth.getSession()).data.session
    sdk.auth.onAuthStateChange((event, next) => {
      if (event === 'INITIAL_SESSION') return
      const previous = session
      session = next
      if (previous?.user.id !== next?.user.id) update()
      if (previous?.access_token !== next?.access_token)
        window.dispatchEvent(new Event('session-change'))
    })
  }
}

export function authorization(simulation = inDemo()) {
  if (standalone) return ''
  if (!simulation) return session ? 'Bearer ' + session.access_token : ''
  const key = 'ap-sim:' + (guest ? 'visitor' : session?.user.id)
  let id = sessionStorage.getItem(key)
  if (!id) {
    id = Array.from(crypto.getRandomValues(new Uint8Array(32)), (x) =>
      x.toString(16).padStart(2, '0'),
    ).join('')
    sessionStorage.setItem(key, id)
  }
  return 'Demo ' + id
}

export async function requestApi(
  path: string,
  init: RequestInit = {},
  simulation = inDemo(),
) {
  const headers = new Headers(init.headers)
  const owner = session?.user.id
  const auth = authorization(simulation)
  if (auth) headers.set('Authorization', auth)
  const result = await fetch(path, { ...init, headers, redirect: 'error' })
  if (
    result.status === 401 &&
    session &&
    auth === 'Bearer ' + session.access_token
  ) {
    const refreshed = await client?.auth.refreshSession()
    if (!refreshed?.data.session) await client?.auth.signOut({ scope: 'local' })
    else if (
      owner &&
      refreshed.data.session.user.id === owner &&
      session?.user.id === owner
    ) {
      headers.set(
        'Authorization',
        'Bearer ' + refreshed.data.session.access_token,
      )
      const retry = await fetch(path, { ...init, headers, redirect: 'error' })
      if (retry.status === 401) await client?.auth.signOut({ scope: 'local' })
      return retry
    }
  }
  return result
}

export type Profile = {
  full_name: string
  dark: boolean | null
  provider: string
  onboarded: boolean
}
export async function profile(change?: Partial<Profile>): Promise<Profile> {
  const r = await requestApi(
    '/api/profile',
    change
      ? {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(change),
        }
      : {},
    false,
  )
  if (!r.ok)
    throw Error(
      (await r.json().catch(() => null))?.detail ||
        'Could not load workspace settings.',
    )
  return r.json()
}

export function applyAppearance(dark: boolean) {
  const theme = dark ? 'dark' : 'light'
  document.documentElement.dataset.theme = theme
  sessionStorage.setItem('tv-appearance', theme)
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', dark ? '#101311' : '#f8f8f4')
}
