import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Card, CardHeader, Input, Select, Button } from '../components/ui'

const defaultForm = {
  provider: 'openai-compatible',
  base_url: '',
  api_key: '',
  model: '',
  temperature: 0.3,
  max_tokens: '',
  timeout: 120,
  fallback_model: '',
}

export default function SettingsPage() {
  const [form, setForm] = useState<any>(defaultForm)
  const [hasKey, setHasKey] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [models, setModels] = useState<string[]>([])
  const [reports, setReports] = useState<any[]>([])

  useEffect(() => {
    api.getAISettings().then(data => {
      setForm({
        ...defaultForm,
        ...data,
        api_key: '',
        max_tokens: data.max_tokens ?? '',
        temperature: data.temperature ?? 0.3,
      })
      setHasKey(!!data.has_api_key)
    }).catch(e => setErr(e.message))
  }, [])

  async function save() {
    setLoading(true); setErr(null); setMsg(null)
    try {
      const payload = {
        ...form,
        temperature: form.temperature === '' ? null : Number(form.temperature),
        max_tokens: form.max_tokens === '' ? null : Number(form.max_tokens),
        timeout: Number(form.timeout || 120),
      }
      const res = await api.saveAISettings(payload)
      setHasKey(!!res.has_api_key)
      setForm((f: any) => ({ ...f, api_key: '' }))
      setMsg('Configurações de IA salvas.')
    } catch (e: any) { setErr(e.message) }
    finally { setLoading(false) }
  }

  async function testConnection() {
    setLoading(true); setErr(null); setMsg(null)
    try {
      const res = await api.testAISettings()
      setMsg(`Conexão IA OK: ${JSON.stringify(res.response).slice(0, 180)}`)
    } catch (e: any) { setErr(e.message) }
    finally { setLoading(false) }
  }

  async function loadReports() {
    try { setReports((await api.getCrashReports()).reports || []) } catch { /* diagnóstico é opcional */ }
  }

  useEffect(() => { loadReports() }, [])

  async function clearReports() {
    try {
      await api.clearCrashReports()
      setReports([])
      setMsg('Relatórios de erro locais removidos.')
    } catch (e: any) { setErr(e.message) }
  }

  async function loadModels() {
    setLoading(true); setErr(null); setMsg(null)
    try {
      const res = await api.listAIModels()
      setModels(res.models)
      if (res.models.length === 0) setErr('O provedor não retornou modelos.')
    } catch (e: any) { setErr(e.message) }
    finally { setLoading(false) }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Configurações</h1>
        <p className="text-gray-400 mt-1">Configure provedores de IA e parâmetros locais. Chaves não são expostas pela API.</p>
      </div>

      <Card className="max-w-4xl">
        <CardHeader title="Provedor de IA" subtitle="Configuração centralizada (DB local). Use Testar conexão e Listar modelos para validar." />
        <div className="p-5 space-y-4">
          {msg && <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-200">{msg}</div>}
          {err && <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{err}</div>}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Field label="Provedor">
              <Select value={form.provider} onChange={e => {
                const p = e.target.value
                let url = form.base_url
                if (p === 'opencode-zen') url = 'https://opencode.ai/zen/v1'
                setForm({ ...form, provider: p, base_url: url })
              }}>
                <option value="openai-compatible">OpenAI-compatible</option>
                <option value="openai">OpenAI</option>
                <option value="gemini">Google Gemini</option>
                <option value="groq">Groq</option>
                <option value="openrouter">OpenRouter</option>
                <option value="opencode-zen">OpenCode Zen (free models)</option>
                <option value="anthropic">Anthropic</option>
                <option value="ollama">Ollama</option>
                <option value="custom">Personalizado</option>
              </Select>
            </Field>
            <Field label="API Base URL">
              <Input value={form.base_url} onChange={e => setForm({ ...form, base_url: e.target.value })} placeholder="https://api.exemplo.com/v1" />
            </Field>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Field label={`API Key ${hasKey ? '(já configurada - deixe vazio para manter)' : ''}`}>
              <Input type="password" value={form.api_key} onChange={e => setForm({ ...form, api_key: e.target.value })} placeholder={hasKey ? '•••••••• (mantida)' : 'sk-...'} />
            </Field>
            <Field label="Modelo">
              <Input value={form.model} onChange={e => setForm({ ...form, model: e.target.value })} placeholder="gpt-4o-mini / llama-3.1-..." />
              {form.provider === 'opencode-zen' && (
                <div className="flex flex-wrap gap-2 mt-2">
                  <span className="text-xs text-gray-500 self-center">Modelos gratuitos:</span>
                  {[
                    { id: 'beam-free', label: 'Beam Free' },
                    { id: 'flint-40b-free', label: 'Flint 40B Free' },
                    { id: 'big-pickle', label: 'Big Pickle' },
                  ].map(m => (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setForm({ ...form, model: m.id })}
                      className={`text-xs px-3 py-1.5 rounded-lg border transition ${form.model === m.id ? 'bg-accent/20 border-accent/40 text-accent' : 'bg-white/5 border-border/70 text-gray-300 hover:bg-white/10'}`}
                    >
                      {m.label}
                    </button>
                  ))}
                </div>
              )}
            </Field>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <Field label="Temperatura"><Input type="number" step="0.1" min="0" max="2" value={form.temperature} onChange={e => setForm({ ...form, temperature: e.target.value })} /></Field>
            <Field label="Max tokens"><Input type="number" min="1" value={form.max_tokens} onChange={e => setForm({ ...form, max_tokens: e.target.value })} placeholder="opcional" /></Field>
            <Field label="Timeout (s)"><Input type="number" min="5" max="600" value={form.timeout} onChange={e => setForm({ ...form, timeout: e.target.value })} /></Field>
            <Field label="Modelo fallback"><Input value={form.fallback_model} onChange={e => setForm({ ...form, fallback_model: e.target.value })} placeholder="opcional" /></Field>
          </div>

          <div className="flex gap-3 pt-2">
            <Button onClick={save} disabled={loading}>{loading ? 'Salvando...' : 'Salvar'}</Button>
            <Button variant="ghost" onClick={testConnection} disabled={loading}>Testar conexão</Button>
            <Button variant="ghost" onClick={loadModels} disabled={loading}>Listar modelos</Button>
          </div>
          {models.length > 0 && (
            <div className="rounded-xl border border-border/70 bg-white/5 p-3">
              <div className="text-xs text-gray-500 mb-2">{models.length} modelos disponíveis — clique para usar:</div>
              <div className="flex flex-wrap gap-2 max-h-48 overflow-auto">
                {models.map(m => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setForm({ ...form, model: m })}
                    className={`text-xs px-2.5 py-1 rounded-lg border transition ${form.model === m ? 'bg-accent/20 border-accent/40 text-accent' : 'bg-white/5 border-border/70 text-gray-300 hover:bg-white/10'}`}
                  >
                    {m}
                  </button>
                ))}
              </div>
            </div>
          )}
          <p className="text-xs text-gray-500">Observação: o modelo usado no OpenCode durante o desenvolvimento não é o provedor de IA do app. Configure aqui o provedor que o ClipForge usará em runtime.</p>
        </div>
      </Card>

      <Card className="max-w-4xl">
        <CardHeader
          title="Diagnóstico"
          subtitle="Relatórios de erro locais (nenhum dado é enviado pela rede)"
          right={<Button variant="ghost" onClick={clearReports} disabled={!reports.length}>Limpar relatórios</Button>}
        />
        <div className="p-5 text-sm text-gray-300">
          {reports.length === 0 ? (
            <div className="text-gray-400">Nenhum relatório de erro. Logs em %LOCALAPPDATA%\ClipForge\logs.</div>
          ) : (
            <div className="space-y-2">
              {reports.map(r => (
                <div key={r.name} className="flex items-center justify-between rounded-xl border border-border/60 bg-white/[0.02] px-3 py-2">
                  <span>{r.name}</span>
                  <a className="text-accent hover:underline" href={`/api/system/crash-reports/${r.name}`} target="_blank">Abrir</a>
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
