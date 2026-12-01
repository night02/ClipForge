import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { Button, Card, CardHeader, Input, Select } from '../components/ui'
import { toast } from '../lib/toast'

const PROVIDERS = [
  { value: 'openai-compatible', label: 'OpenAI-compatible (API local/proxy)' },
  { value: 'gemini', label: 'Gemini' },
  { value: 'groq', label: 'Groq' },
  { value: 'openrouter', label: 'OpenRouter' },
  { value: 'ollama', label: 'Ollama (100% local)' },
  { value: 'custom', label: 'Custom (OpenAI-compatible)' },
]

const STEPS = ['Boas-vindas', 'IA', 'Ambiente', 'Concluir']

export default function Wizard({ onClose }: { onClose?: () => void }) {
  const navigate = useNavigate()
  const [step, setStep] = useState(0)
  const [version, setVersion] = useState('')
  const [health, setHealth] = useState<any>(null)
  const [provider, setProvider] = useState('openai-compatible')
  const [baseUrl, setBaseUrl] = useState('')
  const [model, setModel] = useState('')
  const [apiKey, setApiKey] = useState('')
  const [testing, setTesting] = useState(false)

  useEffect(() => {
    api.health().then((h: any) => { setHealth(h); setVersion(String(h?.version || '')) }).catch(() => setHealth(null))
  }, [])

  function close() {
    localStorage.setItem('clipforge.wizardVersion', version || '0')
    onClose?.()
  }

  function finish() {
    close()
    navigate('/')
  }

  async function saveAndTest() {
    setTesting(true)
    try {
      await api.saveAISettings({ provider, base_url: baseUrl, api_key: apiKey, model })
      const res = await api.testAISettings()
      toast.success(`Conexão com IA validada. Modelo: ${res?.model || model || provider}`)
      setStep(2)
    } catch (e: any) {
      toast.error(e.message || 'Falha ao validar IA')
    } finally {
      setTesting(false)
    }
  }

  const isLocal = provider === 'ollama' || !provider || provider === 'local'

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-6" role="dialog" aria-modal="true" aria-label="Configuração inicial">
      <div className="w-full max-w-2xl rounded-2xl border border-border bg-[#0d1424] p-6 shadow-2xl max-h-[90vh] overflow-auto">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h2 className="text-xl font-semibold text-white">Boas-vindas ao ClipForge</h2>
            <p className="text-sm text-gray-400 mt-1">Configuração inicial • Passo {step + 1} de {STEPS.length}</p>
          </div>
          <button onClick={close} className="text-sm text-gray-400 hover:text-gray-200" aria-label="Fechar assistente">Pular</button>
        </div>

        <div className="mt-5">
          <ol className="flex gap-2" aria-label="Progresso">
            {STEPS.map((s, i) => (
              <li
                key={s}
                className={`h-1.5 flex-1 rounded-full ${i <= step ? 'bg-accent' : 'bg-white/10'}`}
                aria-hidden="true"
              />
            ))}
          </ol>
        </div>

        {step === 0 && (
          <div className="mt-6 space-y-4">
            <p className="text-sm text-gray-300">O ClipForge funciona localmente: você grava/importa vídeos, a IA sugere cortes e o FFmpeg renderiza com legendas.</p>
            <ul className="text-sm text-gray-400 space-y-2 list-disc pl-5">
              <li>Transcrição local com Whisper (sem nuvem).</li>
              <li>Seleção de cortes por IA quando configurada, ou por regras locais.</li>
              <li>Renderização real com FFmpeg + legendas ASS.</li>
            </ul>
          </div>
        )}

        {step === 1 && (
          <div className="mt-6 space-y-4">
            <div>
              <div className="text-sm text-gray-300 mb-1.5">Provedor de IA</div>
              <Select value={provider} onChange={e => setProvider(e.target.value)} className="max-w-md">
                {PROVIDERS.map(p => <option key={p.value} value={p.value}>{p.label}</option>)}
              </Select>
            </div>
            {!isLocal && (
              <>
                <div>
                  <div className="text-sm text-gray-300 mb-1.5">Base URL</div>
                  <Input value={baseUrl} onChange={e => setBaseUrl(e.target.value)} placeholder="https://api.openai.com/v1" />
                </div>
                <div>
                  <div className="text-sm text-gray-300 mb-1.5">Modelo</div>
                  <Input value={model} onChange={e => setModel(e.target.value)} placeholder="gpt-4o-mini" />
                </div>
                <div>
                  <div className="text-sm text-gray-300 mb-1.5">API Key</div>
                  <Input type="password" value={apiKey} onChange={e => setApiKey(e.target.value)} placeholder="sk-..." />
                </div>
              </>
            )}
            {isLocal && <p className="text-sm text-gray-400">Ollama roda 100% local. Sem chave necessária.</p>}
          </div>
        )}

        {step === 2 && (
          <div className="mt-6 space-y-4">
            <p className="text-sm text-gray-300">FFmpeg é gerenciado automaticamente pelo ClipForge no Windows (instalação automática no primeiro uso).</p>
            <div className="text-sm text-gray-400">Ambiente: <span className="text-gray-200">{health ? `Backend online • FFmpeg ${health.ffmpeg ? 'OK' : 'pendente'}` : 'verificando...'}</span></div>
          </div>
        )}

        {step === 3 && (
          <div className="mt-6 space-y-4">
            <p className="text-sm text-gray-300">Tudo pronto. O ClipForge salvará a configuração no seu perfil local e usará o modo sem nuvem para transcrição.</p>
          </div>
        )}

        <div className="mt-6 flex items-center justify-between gap-3">
          {step < STEPS.length - 1 ? (
            <div className="flex items-center gap-2">
              {step > 0 && <Button variant="ghost" onClick={() => setStep((s) => Math.max(0, s - 1))}>Voltar</Button>}
              {step === 1 ? (
                <>
                  <Button variant="ghost" onClick={() => setStep(2)}>Continuar sem testar</Button>
                  <Button onClick={saveAndTest} disabled={testing}>{testing ? 'Testando...' : 'Salvar e testar IA'}</Button>
                </>
              ) : (
                <Button onClick={() => setStep((s) => s + 1)}>Continuar</Button>
              )}
            </div>
          ) : (
            <Button onClick={finish}>Concluir</Button>
          )}
        </div>
      </div>
    </div>
  )
}
