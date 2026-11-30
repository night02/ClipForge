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
  const [form, setForm] = useState({ platform: 'youtube', account_name: '', account_id: '', access_token: '' })

  async function load() {
    try {
      const [p, a] = await Promise.all([api.getSocialPlatforms(), api.getSocialAccounts()])
      setPlatforms(p.platforms || [])
      setAccounts(a)
      setErr(null)
    } catch (e: any) { setErr(e.message) }
  }
  useEffect(() => { load() }, [])

  async function addAccount(e: React.FormEvent) {
    e.preventDefault()
    setErr(null); setMsg(null)
    if (!form.account_name.trim()) { setErr('Informe o nome da conta.'); return }
    try {
      await api.createSocialAccount({
        platform: form.platform,
        account_name: form.account_name.trim(),
        account_id: form.account_id || null,
        access_token: form.access_token || null,
        scopes: platforms.find(p => p.id === form.platform)?.scopes?.join(',') || null,
      })
      setMsg('Conta adicionada.')
      setForm({ platform: form.platform, account_name: '', account_id: '', access_token: '' })
      setShowForm(false)
      await load()
    } catch (e: any) { setErr(e.message) }
  }

  async function testAccount(id: number) {
    try {
      const r = await api.testSocialAccount(id)
      setMsg(r.ok ? `Conta OK: ${r.detail}` : `Falha: ${r.detail}`)
      await load()
    } catch (e: any) { setErr(e.message) }
  }

  async function removeAccount(id: number) {
    if (!confirm('Remover esta conta?')) return
    try { await api.deleteSocialAccount(id); await load() }
    catch (e: any) { setErr(e.message) }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Contas de redes sociais</h1>
        <p className="text-gray-400 mt-1">Gerencie múltiplas contas por plataforma. OAuth automático requer registro de app na plataforma.</p>
      </div>

      {err && <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{err}</div>}
      {msg && <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-200">{msg}</div>}

      <Card>
        <CardHeader title="Plataformas suportadas" subtitle="Conecte várias contas por plataforma" right={<Button onClick={() => setShowForm(!showForm)}>{showForm ? 'Cancelar' : 'Adicionar conta'}</Button>} />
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
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <Field label="ID da conta (opcional)">
                  <Input value={form.account_id} onChange={e => setForm({ ...form, account_id: e.target.value })} placeholder="ID da plataforma" />
                </Field>
                <Field label="Access Token (cole manualmente)">
                  <Input type="password" value={form.access_token} onChange={e => setForm({ ...form, access_token: e.target.value })} placeholder="Token de acesso" />
                </Field>
              </div>
              <div className="text-xs text-gray-500">
                Para obter tokens, consulte a documentação da plataforma. OAuth automático será adicionado quando credenciais de app estiverem configuradas.
              </div>
              <Button type="submit">Salvar conta</Button>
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
                    {a.scopes && <div className="text-xs text-gray-500 mt-0.5">Scopes: {a.scopes}</div>}
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={a.status === 'connected' ? 'ok' : a.status === 'expired' ? 'warn' : 'default'}>{a.status}</Badge>
                    <Button variant="ghost" onClick={() => testAccount(a.id)} className="text-xs">Testar</Button>
                    <Button variant="ghost" onClick={() => removeAccount(a.id)} className="text-xs text-red-300">Remover</Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>

      <Card>
        <CardHeader title="Configuração de OAuth por plataforma" subtitle="O que falta para automação completa" />
        <div className="p-4 space-y-3">
          {platforms.map(p => (
            <div key={p.id} className="p-3 rounded-xl border border-border/50 bg-white/[0.02]">
              <div className="font-medium text-white text-sm">{p.name}</div>
              <div className="text-xs text-gray-400 mt-0.5">Auth: {p.auth_type} • Requer: {p.requires?.join(', ')}</div>
              <div className="text-xs text-gray-500 mt-0.5">Scopes: {p.scopes?.join(', ')}</div>
              <div className="text-xs text-blue-300/80 mt-1">Docs: <a href={p.docs} target="_blank" className="underline">{p.docs}</a></div>
            </div>
          ))}
          <p className="text-xs text-gray-500 mt-2">
            Para ativar OAuth automático: registre um app em cada plataforma, obtenha client_id/secret, configure redirect_uri e implemente o fluxo de autorização. 
            Até lá, use a entrada manual de tokens acima.
          </p>
        </div>
      </Card>
    </div>
  )
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className="block"><div className="text-sm text-gray-300 mb-1.5">{label}</div>{children}</label>
}
