import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Button, Card, CardHeader, Select, Skeleton, Input } from '../components/ui'
import { toast } from '../lib/toast'

const STYLE_LABELS: Record<string, string> = {
  classic: 'Clássico',
  viral: 'Viral (amarelo)',
  neon: 'Neon (roxo)',
  minimalist: 'Minimalista',
  dynamic: 'Dinâmico',
}

export default function Clips() {
  const [clips, setClips] = useState<any[]>([])
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState<number | null>(null)
  const [styleByClip, setStyleByClip] = useState<Record<number, string>>({})
  const [defaultStyle, setDefaultStyle] = useState('viral')
  const [faceTracking, setFaceTracking] = useState<Record<number, boolean>>({})
  const [presets, setPresets] = useState<any[]>([])
  const [newPresetName, setNewPresetName] = useState('')
  const [loading, setLoading] = useState(true)
  const [accounts, setAccounts] = useState<any[]>([])
  const [publishClip, setPublishClip] = useState<any>(null)
  const [publishAccount, setPublishAccount] = useState<number | null>(null)
  const [publishQueue, setPublishQueue] = useState<any[]>([])
  const [publishBusy, setPublishBusy] = useState(false)
  const [publishSchedule, setPublishSchedule] = useState('')
  const [previewClip, setPreviewClip] = useState<any>(null)

  async function load() {
    try {
      setClips(await api.getClips())
      setErr(null)
      setPresets(await api.getPresets())
      setAccounts(await api.getSocialAccounts())
      setPublishQueue(await api.getPublishQueue())
    } catch (e: any) { setErr(e.message) }
    finally { setLoading(false) }
  }
  useEffect(() => { load(); const t = setInterval(load, 5000); return () => clearInterval(t) }, [])

  async function render(id: number) {
    setBusy(id)
    try {
      const style = styleByClip[id] || defaultStyle
      const ft = faceTracking[id] || false
      await api.renderClip(id, { subtitle_style: style, resolution: '1080p', enable_face_tracking: ft })
      await load()
      toast.success(`Corte #${id} renderizado com legenda "${style}".`)
    }
    catch (e: any) { setErr(e.message); toast.error(e.message || 'Falha no render') }
    finally { setBusy(null) }
  }

  async function renderAll() {
    const targets = clips.filter(c => c.status !== 'ready' && c.status !== 'rendering')
    if (targets.length === 0) { toast.info('Nenhum corte pendente para renderizar.'); return }
    setErr(null)
    for (const c of targets) {
      try {
        const style = styleByClip[c.id] || defaultStyle
        const ft = faceTracking[c.id] || false
        await api.renderClip(c.id, { subtitle_style: style, resolution: '1080p', enable_face_tracking: ft })
      } catch (e: any) {
        setErr(e.message || `Falha no corte #${c.id}`)
        toast.error(e.message || `Falha no corte #${c.id}`)
      }
    }
    await load()
    toast.success(`${targets.length} corte(s) processado(s).`)
  }

  async function previewSubtitles(id: number) {
    try {
      const style = styleByClip[id] || defaultStyle
      const ass = await api.getClipSubtitles(id, style)
      const blob = new Blob([ass], { type: 'text/plain' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `clip_${id}_${style}.ass`
      a.click()
      URL.revokeObjectURL(url)
      toast.success('Legenda .ass baixada.')
    } catch (e: any) { setErr(e.message); toast.error(e.message || 'Falha ao exportar legenda') }
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-48" />
        <Card className="p-4 space-y-3">
          {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-20" />)}
        </Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Cortes gerados</h1>
        <p className="text-gray-400 mt-1">Sugestões da IA e clipes renderizados com legendas queimadas (ASS). Renderização real via FFmpeg.</p>
      </div>

      <Card className="max-w-3xl">
        <CardHeader title="Estilo de legenda padrão" subtitle="Aplicado ao renderizar clipes sem estilo específico" />
        <div className="p-4 flex items-center gap-3">
          <Select value={defaultStyle} onChange={e => setDefaultStyle(e.target.value)} className="max-w-xs">
            {Object.entries(STYLE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
          <span className="text-xs text-gray-500">Estilos: clássico, viral (amarelo), neon (roxo), minimalista, dinâmico</span>
        </div>
      </Card>

      <Card className="max-w-3xl">
        <CardHeader title="Presets de estilo" subtitle="Salve e reutilize combinações de estilo/aspecto" />
        <div className="p-4 space-y-3">
          <div className="flex items-center gap-2">
            <Input value={newPresetName} onChange={e => setNewPresetName(e.target.value)} placeholder="Nome do preset" className="max-w-xs" />
            <Button variant="ghost" className="text-xs" onClick={async () => {
              if (!newPresetName.trim()) { setErr('Informe um nome para o preset.'); return }
              try {
                await api.createPreset({ name: newPresetName, subtitle_style: defaultStyle, aspect: '9:16', resolution: '1080p', enable_face_tracking: false })
                setNewPresetName('')
                await load()
                toast.success('Preset salvo.')
              } catch (e: any) { setErr(e.message); toast.error(e.message || 'Falha ao salvar preset') }
            }}>Salvar preset atual</Button>
          </div>
          {presets.length === 0 && <div className="text-sm text-gray-400">Nenhum preset salvo.</div>}
          <div className="space-y-2">
            {presets.map(p => (
              <div key={p.id} className="flex items-center justify-between gap-3 p-2 rounded-xl border border-border/60 bg-white/[0.02]">
                <div className="min-w-0">
                  <div className="text-sm text-white font-medium truncate">{p.name}</div>
                  <div className="text-xs text-gray-400">{p.subtitle_style || 'classic'} • {p.aspect} • {p.resolution}</div>
                </div>
                <div className="flex items-center gap-2">
                  <Button variant="ghost" className="text-xs" onClick={() => { setDefaultStyle(p.subtitle_style || 'viral'); toast.info(`Preset "${p.name}" aplicado.`) }}>Aplicar</Button>
                  <Button variant="ghost" className="text-xs" onClick={async () => {
                    try { await api.deletePreset(p.id); await load(); toast.success('Preset removido.') }
                    catch (e: any) { setErr(e.message); toast.error(e.message || 'Falha ao remover preset') }
                  }}>Remover</Button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </Card>

      {err && <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{err}</div>}

      <Card>
        <CardHeader title="Clipes" subtitle="Sugestões, status, legendas e exportação" right={<Button variant="ghost" className="text-xs" onClick={renderAll}>Renderizar todos pendentes</Button>} />
        <div className="p-4 space-y-3">
          {clips.length === 0 && <div className="text-sm text-gray-400">Nenhum corte ainda. Crie um projeto, importe vídeo e gere cortes.</div>}
          {clips.map(c => (
            <div key={c.id} className="p-4 rounded-xl border border-border/60 bg-white/[0.02] flex flex-col gap-3">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                <div className="flex items-center gap-3 min-w-0">
                  {c.thumbnail_path && <img src={`/api/media/file?path=${encodeURIComponent(c.thumbnail_path)}`} alt="" className="w-20 h-12 rounded object-cover bg-white/5 shrink-0" onError={e => { (e.target as HTMLImageElement).style.opacity = '0.3' }} />}
                  <div className="min-w-0">
                  <div className="font-medium text-white truncate">{c.title} <span className="text-gray-500 text-xs">#{c.id}</span></div>
                  <div className="text-xs text-gray-400 mt-0.5">{c.start_sec?.toFixed?.(2)}s - {c.end_sec?.toFixed?.(2)}s • score {c.score ?? '-'} • {c.aspect}</div>
                  {c.rationale && <div className="text-xs text-gray-500 mt-1 line-clamp-2">{c.rationale}</div>}
                  {c.output_path && <div className="text-xs text-emerald-300/80 mt-1 break-all">{c.output_path}</div>}
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <Badge tone={c.status === 'ready' ? 'ok' : c.status === 'failed' ? 'err' : 'default'}>{c.status}</Badge>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <label className="flex items-center gap-1.5 text-xs text-gray-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={faceTracking[c.id] || false}
                    onChange={e => setFaceTracking({ ...faceTracking, [c.id]: e.target.checked })}
                    className="rounded border-border/80 bg-[#0B1222] text-accent focus:ring-accent/40"
                  />
                  Enquadramento inteligente (rostos)
                </label>
                <Select
                  value={styleByClip[c.id] || defaultStyle}
                  onChange={e => setStyleByClip({ ...styleByClip, [c.id]: e.target.value })}
                  className="max-w-[160px] text-xs"
                >
                  {Object.entries(STYLE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </Select>
                <Button variant="ghost" onClick={() => render(c.id)} disabled={busy === c.id || c.status === 'rendering'} className="text-xs">
                  {busy === c.id ? 'Renderizando...' : 'Renderizar com legenda'}
                </Button>
                <Button variant="ghost" onClick={() => previewSubtitles(c.id)} className="text-xs">
                  Baixar .ass
                </Button>
                {c.output_path && <a className="text-xs px-3 py-2 rounded-xl bg-white/5 border border-border/70 hover:bg-white/10" href={`/api/media/file?path=${encodeURIComponent(c.output_path)}`} target="_blank">Abrir vídeo</a>}
                {c.output_path && <Button variant="ghost" className="text-xs" onClick={() => setPreviewClip(c)}>Reproduzir</Button>}
                {c.output_path && <Button variant="ghost" className="text-xs" onClick={() => { setPublishClip(c); setPublishAccount(accounts[0]?.id ?? null) }}>Publicar</Button>}
              </div>
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <CardHeader title="Fila de publicação" subtitle="Clipes enviados para redes sociais" />
        <div className="p-4 space-y-2">
          {publishQueue.length === 0 && <div className="text-sm text-gray-400">Nenhuma publicação na fila.</div>}
          {publishQueue.map(q => (
            <div key={q.id} className="flex items-center justify-between gap-3 p-2 rounded-xl border border-border/60 bg-white/[0.02]">
              <div className="min-w-0">
                <div className="text-sm text-white">#{q.id} • clip {q.clip_id} • {q.platform}</div>
                <div className="text-xs text-gray-400 truncate">{q.published_url || q.error || q.status}</div>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={q.status === 'published' ? 'ok' : q.status === 'failed' ? 'err' : 'default'}>{q.status}</Badge>
                {q.status === 'failed' && <Button variant="ghost" className="text-xs" onClick={async () => { try { await api.retryPublish(q.id); await load(); toast.success('Reenfileirado.') } catch (e: any) { setErr(e.message) } }}>Tentar novamente</Button>}
                {q.status !== 'published' && <Button variant="ghost" className="text-xs" onClick={async () => { try { await api.cancelPublish(q.id); await load() } catch (e: any) { setErr(e.message) } }}>Cancelar</Button>}
              </div>
            </div>
          ))}
        </div>
      </Card>

      {publishClip && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-6" onClick={() => setPublishClip(null)}>
          <div className="w-full max-w-md rounded-2xl border border-border bg-[#0d1424] p-6" onClick={e => e.stopPropagation()}>
            <h3 className="text-lg font-semibold text-white">Publicar corte #{publishClip.id}</h3>
            <p className="text-sm text-gray-400 mt-1">Selecione a conta de destino.</p>
            <div className="mt-4">
              <div className="text-sm text-gray-300 mb-1.5">Conta</div>
              <Select value={publishAccount ?? ''} onChange={e => setPublishAccount(Number(e.target.value))} className="max-w-md">
                {accounts.length === 0 && <option value="">Nenhuma conta conectada</option>}
                {accounts.map(a => <option key={a.id} value={a.id}>{a.platform} • {a.account_name || a.id}</option>)}
              </Select>
            </div>
            <div className="mt-4">
              <div className="text-sm text-gray-300 mb-1.5">Agendar para (opcional)</div>
              <Input type="datetime-local" value={publishSchedule} onChange={e => setPublishSchedule(e.target.value)} className="max-w-md" />
              <p className="text-xs text-gray-500 mt-1">Deixe vazio para publicar agora.</p>
            </div>
            <div className="mt-4 flex items-center justify-between gap-3">
              <Button variant="ghost" onClick={() => setPublishClip(null)}>Cancelar</Button>
              <Button
                disabled={!publishAccount || publishBusy}
                onClick={async () => {
                  if (!publishAccount) return
                  setPublishBusy(true)
                  try {
                    const payload: any = { clip_id: publishClip.id, account_id: publishAccount }
                    if (publishSchedule) payload.scheduled_at = new Date(publishSchedule).toISOString()
                    const job = await api.queuePublish(payload)
                    if (!publishSchedule) {
                      await api.runPublish(job.id)
                      toast.success('Publicação processada.')
                    } else {
                      toast.success('Publicação agendada.')
                    }
                    await load()
                    setPublishClip(null)
                    setPublishSchedule('')
                  } catch (e: any) {
                    setErr(e.message)
                    toast.error(e.message || 'Falha na publicação')
                    await load()
                  } finally {
                    setPublishBusy(false)
                  }
                }}
              >
                {publishBusy ? 'Publicando...' : 'Publicar agora'}
              </Button>
            </div>
          </div>
        </div>
      )}

      {previewClip && previewClip.output_path && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-6" onClick={() => setPreviewClip(null)}>
          <div className="w-full max-w-3xl rounded-2xl border border-border bg-[#0d1424] p-4" onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between mb-3">
              <div className="text-sm text-white truncate">{previewClip.title}</div>
              <button onClick={() => setPreviewClip(null)} className="text-gray-400 hover:text-gray-200">✕</button>
            </div>
            <div className="aspect-video bg-black rounded-xl overflow-hidden">
              <video src={`/api/media/file?path=${encodeURIComponent(previewClip.output_path)}`} controls className="w-full h-full" />
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
