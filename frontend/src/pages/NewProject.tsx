import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { Card, CardHeader, Input, Select, Button, Badge } from '../components/ui'

const PLATFORM_LABELS: Record<string, string> = {
  youtube: 'YouTube',
  twitch: 'Twitch',
  kick: 'Kick',
  generic: 'URL direta',
}

export default function NewProject() {
  const nav = useNavigate()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const [urlValidation, setUrlValidation] = useState<any>(null)
  const [validating, setValidating] = useState(false)
  const [form, setForm] = useState({
    name: '',
    source_type: 'upload',
    source_url: '',
    language: 'auto',
    target_aspect: '9:16',
    max_height: 1080,
  })

  async function validateUrl() {
    if (!form.source_url.trim()) { setUrlValidation(null); return }
    setValidating(true)
    try {
      const r = await api.validateUrl(form.source_url.trim())
      setUrlValidation(r)
      if (r.valid && r.info?.title && !form.name) {
        setForm(f => ({ ...f, name: r.info.title.slice(0, 80) }))
      }
    } catch (e: any) {
      setUrlValidation({ valid: false, message: e.message })
    } finally { setValidating(false) }
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    if (!form.name.trim()) { setError('Informe o nome do projeto.'); return }
    if (form.source_type === 'upload' && !file) { setError('Selecione um arquivo de vídeo.'); return }
    if (form.source_type !== 'upload' && !form.source_url.trim()) { setError('Informe a URL do vídeo.'); return }
    if (form.source_type !== 'upload' && urlValidation && !urlValidation.valid) { setError(urlValidation.message); return }

    setLoading(true)
    try {
      const project = await api.createProject({
        name: form.name.trim(),
        source_type: form.source_type,
        source_url: form.source_type !== 'upload' ? form.source_url.trim() : null,
        language: form.language,
        target_aspect: form.target_aspect,
      })
      if (form.source_type === 'upload' && file) {
        await api.uploadVideo(project.id, file)
      } else if (form.source_type !== 'upload') {
        await api.importFromUrl(project.id, form.source_url.trim(), form.max_height)
      }
      nav('/videos')
    } catch (e: any) {
      setError(e.message || 'Falha ao criar projeto')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Novo projeto</h1>
        <p className="text-gray-400 mt-1">Importe um vídeo por upload ou URL (YouTube, Twitch, Kick e links diretos).</p>
      </div>

      <Card className="max-w-3xl">
        <CardHeader title="Importação e configuração" subtitle="Upload local funcional e importação por URL via yt-dlp (sem bypass de DRM)" />
        <form className="p-5 space-y-4" onSubmit={onSubmit}>
          {error && <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{error}</div>}

          <Field label="Nome do projeto">
            <Input value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder="Ex: Podcast #42 - Melhores momentos" />
          </Field>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Field label="Fonte">
              <Select value={form.source_type} onChange={e => setForm({ ...form, source_type: e.target.value })}>
                <option value="upload">Upload de arquivo</option>
                <option value="youtube">YouTube (URL)</option>
                <option value="twitch">Twitch (URL)</option>
                <option value="kick">Kick (URL)</option>
                <option value="url">URL direta de vídeo</option>
              </Select>
            </Field>
            <Field label="Idioma">
              <Select value={form.language} onChange={e => setForm({ ...form, language: e.target.value })}>
                <option value="auto">Detectar automaticamente</option>
                <option value="pt">Português (BR)</option>
                <option value="en">Inglês</option>
                <option value="es">Espanhol</option>
              </Select>
            </Field>
          </div>

          {form.source_type === 'upload' ? (
            <Field label="Arquivo de vídeo">
              <input
                type="file"
                accept="video/*,.mkv"
                onChange={e => setFile(e.target.files?.[0] || null)}
                className="block w-full text-sm text-gray-300 file:mr-4 file:rounded-lg file:border-0 file:bg-accent/20 file:px-4 file:py-2 file:text-accent hover:file:bg-accent/30"
              />
              <p className="text-xs text-gray-500 mt-1">Formatos comuns: mp4, mov, mkv, webm, avi.</p>
            </Field>
          ) : (
            <Field label="URL do vídeo">
              <div className="flex gap-2">
                <Input
                  value={form.source_url}
                  onChange={e => setForm({ ...form, source_url: e.target.value })}
                  placeholder="https://www.youtube.com/watch?v=... ou https://twitch.tv/..."
                  onBlur={validateUrl}
                />
                <Button type="button" variant="ghost" onClick={validateUrl} disabled={validating}>
                  {validating ? '...' : 'Validar'}
                </Button>
              </div>
              {urlValidation && (
                <div className={`mt-2 text-xs p-2 rounded-lg border ${urlValidation.valid ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200' : 'border-red-500/30 bg-red-500/10 text-red-200'}`}>
                  {urlValidation.message}
                  {urlValidation.valid && urlValidation.platform && (
                    <span className="ml-2"><Badge tone="ok">{PLATFORM_LABELS[urlValidation.platform] || urlValidation.platform}</Badge></span>
                  )}
                  {urlValidation.valid && urlValidation.info?.title && (
                    <div className="mt-1 text-gray-300">Título: {urlValidation.info.title} {urlValidation.info.duration_sec ? `• ${Math.round(urlValidation.info.duration_sec)}s` : ''}</div>
                  )}
                </div>
              )}
              <p className="text-xs text-amber-300/80 mt-1">Importação via yt-dlp. Sem bypass de DRM ou restrições de acesso.</p>
            </Field>
          )}

          {form.source_type !== 'upload' && (
            <Field label="Qualidade máxima (altura em px)">
              <Select value={form.max_height} onChange={e => setForm({ ...form, max_height: Number(e.target.value) })}>
                <option value={360}>360p</option>
                <option value={480}>480p</option>
                <option value={720}>720p</option>
                <option value={1080}>1080p</option>
              </Select>
            </Field>
          )}

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <Field label="Formato de saída">
              <Select value={form.target_aspect} onChange={e => setForm({ ...form, target_aspect: e.target.value })}>
                <option value="9:16">9:16 (TikTok/Reels/Shorts)</option>
                <option value="16:9">16:9 (YouTube)</option>
                <option value="1:1">1:1 (Instagram)</option>
                <option value="4:5">4:5 (Instagram)</option>
              </Select>
            </Field>
            <Field label="Cortes desejados (planejado)"><Input defaultValue="5" disabled /></Field>
            <Field label="Duração alvo (planejado)"><Input defaultValue="30-60s" disabled /></Field>
          </div>

          <div className="flex gap-3 pt-2">
            <Button type="submit" disabled={loading}>{loading ? 'Criando/importando...' : 'Criar projeto'}</Button>
            <Button type="button" variant="ghost" onClick={() => nav('/')}>Cancelar</Button>
          </div>
        </form>
      </Card>
    </div>
  )
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <div className="text-sm text-gray-300 mb-1.5">{label}</div>
      {children}
    </label>
  )
}
