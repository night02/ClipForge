import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Button, Card, CardHeader, Input, Select } from '../components/ui'

const PLATFORM_LABELS: Record<string, string> = {
  youtube: 'YouTube',
  tiktok: 'TikTok',
  instagram: 'Instagram',
  twitter: 'X (Twitter)',
}

export default function SocialAccounts() {
  const [accounts, setAccounts] = useState<any[]>([])
  const [platforms, setPlatforms] = useState<any[]>([])
  const [err, setErr] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [oauthPlatform, setOauthPlatform] = useState('youtube')
  const [oauthConfig, setOauthConfig] = useState<any>({ client_id: '', client_secret: '', redirect_uri: '' })
  const [form, setForm] = useState({ platform: 'youtube', account_name: '', account_id: '', access_token: '', refresh_token: '' })

  async function load() {
    try {
      const [p, a] = await Promise.all([api.getSocialPlatforms(), api.getSocialAccounts()])
      setPlatforms(p.platforms || [])
      setAccounts(a)
      setErr(null)
    } catch (e: any) { setErr(e.message) }
  }
  useEffect(() => { load() }, [])

  useEffect(() => {
    api.getOAuthConfig(oauthPlatform)
      .then(c => setOauthConfig({ client_id: c.client_id || '', client_secret: '', redirect_uri: c.redirect_uri || '' }))
      .catch((e: any) => setErr(e.message))
  }, [oauthPlatform])

  async function addAccount(e: React.FormEvent) {
    e.preventDefault()
    setErr(null); setMsg(null)
    if (!form.account_name.trim()) { setErr('Informe o nome da conta.'); return }
    if (!form.access_token.trim()) { setErr('Cole um access token ou use o OAuth acima.'); return }
    try {
      const r = await api.createSocialAccount({
        platform: form.platform,
        account_name: form.account_name.trim(),
        account_id: form.account_id || null,
        access_token: form.access_token.trim(),
        refresh_token: form.refresh_token.trim() || null,
        scopes: platforms.find(p => p.id === form.platform)?.scopes?.join(',') || null,
      })
      setMsg(r.status === 'connected'
        ? `Conta conectada e validada: ${r.account_name || r.account_id || r.id}.`
        : `Conta salva, mas a validação falhou: ${r.last_error || 'verifique o token'}.`)
      setForm({ platform: form.platform, account_name: '', account_id: '', access_token: '', refresh_token: '' })
      setShowForm(false)
      await load()
    } catch (e: any) { setErr(e.message) }
  }

  async function testAccount(id: number) {
    setErr(null); setMsg(null)
    try {
      const r = await api.testSocialAccount(id)
      if (r.ok) setMsg(`Conta OK: ${r.detail}`)
      else setErr(`Falha: ${r.detail}`)
      await load()
    } catch (e: any) { setErr(e.message) }
  }

  async function refreshAccount(id: number) {
    setErr(null); setMsg(null)
    try {
      const r = await api.refreshSocialAccount(id)
      setMsg(`Token renovado: ${r.detail}`)
      await load()
    } catch (e: any) { setErr(e.message) }
  }

  async function removeAccount(id: number) {
    if (!confirm('Remover esta conta?')) return
    try { await api.deleteSocialAccount(id); await load() }
    catch (e: any) { setErr(e.message) }
  }

  async function saveOAuthConfig() {
    setErr(null); setMsg(null)
    try {
      await api.saveOAuthConfig(oauthPlatform, oauthConfig)
      setMsg(`Credenciais do ${PLATFORM_LABELS[oauthPlatform]} salvas com segurança.`)
    } catch (e: any) { setErr(e.message) }
  }

  async function connectOAuth() {
    setErr(null); setMsg(null)
    try {
      const r = await api.getOAuthUrl(oauthPlatform)
      const win = window.open(r.url, '_blank', 'width=600,height=700')
      if (!win) { setMsg('Pop-up bloqueado. Abra este link manualmente: ' + r.url); return }
      setMsg('Janela de autorização aberta. Volte ao ClipForge após autorizar.')
      // Poll until popup closes, then refresh accounts
      const timer = setInterval(() => {
        if (win.closed) {
          clearInterval(timer)
          load()
          setMsg(`Autorização concluída. Contas atualizadas.`)
        }
      }, 1000)
      setTimeout(() => clearInterval(timer), 300000)
    } catch (e: any) { setErr(e.message) }
  }

  const tone = (status: string) => status === 'connected' ? 'ok' : status === 'error' || status === 'expired' ? 'warn' : 'default'

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Contas de redes sociais</h1>
        <p className="text-gray-400 mt-1">Conexões reais: o botão “Testar” consulta a API da plataforma. Tokens ficam criptografados neste computador.</p>
      </div>

      {err && <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{err}</div>}
      {msg && <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-200">{msg}</div>}

      <Card>
        <CardHeader title="Conexão automática (OAuth)" subtitle="Configure as credenciais do seu app e autorize com um clique" />
        <div className="p-4 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <Field label="Plataforma">
              <Select value={oauthPlatform} onChange={e => setOauthPlatform(e.target.value)}>
                {platforms.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
              </Select>
            </Field>
            <Field label="Redirect URI (use exatamente esta no app da plataforma)">
              <Input value={oauthConfig.redirect_uri} onChange={e => setOauthConfig({ ...oauthConfig, redirect_uri: e.target.value })} />
            </Field>
            <Field label="Client ID / Client key">
              <Input value={oauthConfig.client_id} onChange={e => setOauthConfig({ ...oauthConfig, client_id: e.target.value })} placeholder="Client ID" />
            </Field>
            <Field label="Client Secret">
              <Input type="password" value={oauthConfig.client_secret} onChange={e => setOauthConfig({ ...oauthConfig, client_secret: e.target.value })} placeholder={oauthConfig.has_client_secret ? '•••••••• (mantido)' : 'Client Secret'} />
            </Field>
          </div>
          <div className="text-xs text-gray-500">
            Scopes: {platforms.find(p => p.id === oauthPlatform)?.scopes?.join(', ')}
            {' • '}Documentação: <a className="underline text-blue-300/80" href={platforms.find(p => p.id === oauthPlatform)?.docs} target="_blank">registrar app</a>
          </div>
          <div className="flex gap-2">
            <Button onClick={saveOAuthConfig}>Salvar credenciais</Button>
            <Button onClick={connectOAuth}>Conectar via OAuth</Button>
          </div>
        </div>
      </Card>

      <Card>
        <CardHeader title="Contas conectadas" subtitle="Múltiplas contas por plataforma" right={<Button onClick={() => setShowForm(!showForm)}>{showForm ? 'Cancelar' : 'Adicionar token manual'}</Button>} />
        <div className="p-4">
          {showForm && (
            <form className="space-y-3 mb-4 p-4 rounded-xl border border-border/60 bg-white/[0.02]" onSubmit={addAccount}>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <Field label="Plataforma">
                  <Select value={form.platform} onChange={e => setForm({ ...form, platform: e.target.value })}>
                    {platforms.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
                  </Select>
                </Field>
                <Field label="Nome da conta">
                  <Input value={form.account_name} onChange={e => setForm({ ...form, account_name: e.target.value })} placeholder="Ex: Canal Principal" />
                </Field>
                <Field label="ID da conta (opcional)">
                  <Input value={form.account_id} onChange={e => setForm({ ...form, account_id: e.target.value })} placeholder="ID da plataforma" />
                </Field>
                <Field label="Access Token">
                  <Input type="password" value={form.access_token} onChange={e => setForm({ ...form, access_token: e.target.value })} placeholder="Token de acesso" />
                </Field>
                <Field label="Refresh Token (opcional)">
                  <Input type="password" value={form.refresh_token} onChange={e => setForm({ ...form, refresh_token: e.target.value })} placeholder="Para renovação automática" />
                </Field>
              </div>
              <div className="text-xs text-gray-500">O token é validado com uma chamada real à API antes de marcar a conta como conectada.</div>
              <Button type="submit">Salvar e validar</Button>
            </form>
          )}

          {accounts.length === 0 ? (
            <div className="text-sm text-gray-400">Nenhuma conta conectada ainda.</div>
          ) : (
            <div className="space-y-2">
              {accounts.map(a => (
                <div key={a.id} className="p-4 rounded-xl border border-border/60 bg-white/[0.02] flex flex-col md:flex-row md:items-center justify-between gap-3">
                  <div>
                    <div className="font-medium text-white">{a.account_name} <span className="text-gray-500 text-xs">#{a.id}</span></div>
                    <div className="text-xs text-gray-400">{PLATFORM_LABELS[a.platform] || a.platform} • {a.account_id || 'sem ID'}</div>
                    {a.last_error && <div className="text-xs text-red-300 mt-0.5">{a.last_error}</div>}
                    {a.has_refresh_token && <div className="text-xs text-gray-500 mt-0.5">Renovação automática disponível</div>}
                  </div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <Badge tone={tone(a.status)}>{a.status}</Badge>
                    <Button variant="ghost" onClick={() => testAccount(a.id)} className="text-xs">Testar</Button>
                    {a.has_refresh_token && <Button variant="ghost" onClick={() => refreshAccount(a.id)} className="text-xs">Renovar</Button>}
                    <Button variant="ghost" onClick={() => removeAccount(a.id)} className="text-xs text-red-300">Remover</Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>
    </div>
  )
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className="block"><div className="text-sm text-gray-300 mb-1.5">{label}</div>{children}</label>
}
