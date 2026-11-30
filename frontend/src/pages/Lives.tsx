import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Button, Card, CardHeader, Input, Select } from '../components/ui'

export default function Lives() {
  const [sessions, setSessions] = useState<any[]>([])
  const [activeSessions, setActiveSessions] = useState<any[]>([])
  const [captureStats, setCaptureStats] = useState<any>(null)
  const [err, setErr] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({ name: '', source_url: '', buffer_minutes: 10, chunk_duration_sec: 30 })
  const [selectedSession, setSelectedSession] = useState<any>(null)
  const [exportStart, setExportStart] = useState(0)
  const [exportEnd, setExportEnd] = useState(60)

  async function load() {
    try {
      const [s, a, c] = await Promise.all([api.getLiveSessions(), api.getActiveLiveSessions(), api.getLiveCaptureStats()])
      setSessions(s)
      setActiveSessions(a)
      setCaptureStats(c)
      setErr(null)
    } catch (e: any) { setErr(e.message) }
  }
  useEffect(() => { load(); const t = setInterval(load, 5000); return () => clearInterval(t) }, [])

  async function startSession(e: React.FormEvent) {
    e.preventDefault()
    setErr(null); setMsg(null)
    if (!form.name.trim() || !form.source_url.trim()) { setErr('Preencha nome e URL.'); return }
    try {
      const s = await api.startLive(form)
      setMsg(`Captura iniciada: ${s.name}`)
      setShowForm(false)
      setForm({ name: '', source_url: '', buffer_minutes: 10, chunk_duration_sec: 30 })
      await load()
    } catch (e: any) { setErr(e.message) }
  }

  async function stopSession(id: number) {
    if (!confirm('Parar a captura?')) return
    try {
      await api.stopLive(id)
      setMsg('Captura parada. Gravação salva.')
      await load()
    } catch (e: any) { setErr(e.message) }
  }

  async function deleteSession(id: number) {
    if (!confirm('Remover sessão?')) return
    try { await api.deleteLiveSession(id); await load(); if (selectedSession?.id === id) setSelectedSession(null) }
    catch (e: any) { setErr(e.message) }
  }

  async function exportClip() {
    if (!selectedSession) return
    try {
      const r = await api.exportLiveClip(selectedSession.id, exportStart, exportEnd)
      setMsg(`Clip exportado: ${r.path}`)
    } catch (e: any) { setErr(e.message) }
  }

  async function selectSession(s: any) {
    try { setSelectedSession(await api.getLiveSession(s.id)) }
    catch (e: any) { setErr(e.message) }
  }

  const moments = selectedSession?.moments || []
  const clips = selectedSession?.suggested_clips || []

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Lives</h1>
        <p className="text-gray-400 mt-1">Captura de transmissões, buffer circular, análise em tempo real e sugestões de corte.</p>
      </div>

      {err && <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{err}</div>}
      {msg && <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-200">{msg}</div>}

      <Card>
        <CardHeader title="Nova captura" subtitle="Inicie a gravação de uma transmissão ao vivo" right={<Button onClick={() => setShowForm(!showForm)}>{showForm ? 'Cancelar' : 'Iniciar captura'}</Button>} />
        {showForm && (
          <form className="p-5 space-y-4" onSubmit={startSession}>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Field label="Nome da sessão">
                <Input value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder="Ex: Live de sábado" />
              </Field>
              <Field label="URL da transmissão">
                <Input value={form.source_url} onChange={e => setForm({ ...form, source_url: e.target.value })} placeholder="https://twitch.tv/... ou YouTube live" />
              </Field>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Field label="Buffer circular (minutos)">
                <Select value={form.buffer_minutes} onChange={e => setForm({ ...form, buffer_minutes: Number(e.target.value) })}>
                  <option value={5}>5 min</option>
                  <option value={10}>10 min</option>
                  <option value={15}>15 min</option>
                  <option value={30}>30 min</option>
                </Select>
              </Field>
              <Field label="Duração do chunk (segundos)">
                <Select value={form.chunk_duration_sec} onChange={e => setForm({ ...form, chunk_duration_sec: Number(e.target.value) })}>
                  <option value={15}>15s</option>
                  <option value={30}>30s</option>
                  <option value={60}>60s</option>
                </Select>
              </Field>
            </div>
            <Button type="submit">Iniciar captura</Button>
          </form>
        )}
      </Card>

      {/* Multi-live dashboard */}
      {activeSessions.length > 0 && (
        <Card>
          <CardHeader title="Capturas ativas (Multi-Live)" subtitle={`${activeSessions.length}/${captureStats?.max_concurrent || 2} streams simultâneos`} />
          <div className="p-4 grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
            {activeSessions.map(s => {
              const stats = captureStats?.sessions?.[s.id]
              return (
                <div key={s.id} className="p-3 rounded-xl border border-emerald-500/30 bg-emerald-500/5 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-white font-medium truncate">{s.name}</span>
                    <Badge tone="warn">REC</Badge>
                  </div>
                  <div className="text-xs text-gray-400">{s.platform} • {Math.round(s.duration_sec || 0)}s</div>
                  <div className="text-xs text-gray-400">{s.moments?.length || 0} momentos • {s.suggested_clips?.length || 0} clipes</div>
                  {stats && (
                    <div className="text-xs text-gray-500">
                      CPU: {stats.cpu_percent ?? '-'}% • RAM: {stats.memory_mb ?? '-'}MB
                    </div>
                  )}
                  <div className="flex gap-2">
                    <Button variant="ghost" onClick={() => stopSession(s.id)} className="text-xs text-red-300">Parar</Button>
                    <Button variant="ghost" onClick={() => selectSession(s)} className="text-xs">Detalhes</Button>
                  </div>
                </div>
              )
            })}
          </div>
          {captureStats && activeSessions.length >= (captureStats.max_concurrent || 2) && (
            <div className="px-4 pb-4 text-xs text-amber-300/80">
              Limite de capturas simultâneas atingido. Pare uma captura para iniciar outra.
            </div>
          )}
        </Card>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        {/* Sessions list */}
        <Card>
          <CardHeader title="Sessões" subtitle="Histórico de capturas" />
          <div className="p-4 space-y-2">
            {sessions.length === 0 && <div className="text-sm text-gray-400">Nenhuma sessão de live.</div>}
            {sessions.map(s => (
              <div key={s.id} className={`p-3 rounded-xl border cursor-pointer transition ${selectedSession?.id === s.id ? 'border-accent/50 bg-accent/10' : 'border-border/50 bg-white/[0.02] hover:bg-white/5'}`} onClick={() => selectSession(s)}>
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <div className="text-sm text-white font-medium">{s.name}</div>
                    <div className="text-xs text-gray-400">{s.platform} • {s.duration_sec ? `${Math.round(s.duration_sec)}s` : '-'} • {s.moments?.length || 0} momentos</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={s.status === 'recording' ? 'warn' : s.status === 'stopped' ? 'ok' : s.status === 'error' ? 'err' : 'default'}>{s.status}</Badge>
                    {s.status === 'recording' && <Button variant="ghost" onClick={(e) => { e.stopPropagation(); stopSession(s.id) }} className="text-xs text-red-300">Parar</Button>}
                    <Button variant="ghost" onClick={(e) => { e.stopPropagation(); deleteSession(s.id) }} className="text-xs text-red-300">Remover</Button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </Card>

        {/* Session detail */}
        <Card>
          <CardHeader title="Detalhes da sessão" subtitle={selectedSession ? selectedSession.name : 'Selecione uma sessão'} />
          <div className="p-4 space-y-4">
            {!selectedSession ? (
              <div className="text-sm text-gray-400">Selecione uma sessão para ver detalhes.</div>
            ) : (
              <>
                <div className="text-xs text-gray-400 space-y-1">
                  <div>Status: <Badge tone={selectedSession.status === 'recording' ? 'warn' : selectedSession.status === 'stopped' ? 'ok' : 'default'}>{selectedSession.status}</Badge></div>
                  <div>Duração: {selectedSession.duration_sec ? `${Math.round(selectedSession.duration_sec)}s` : '-'}</div>
                  <div>Buffer: {selectedSession.buffer_minutes} min</div>
                  <div>Momentos detectados: {selectedSession.moments?.length || 0}</div>
                  <div>Sugestões de corte: {selectedSession.suggested_clips?.length || 0}</div>
                  {selectedSession.error && <div className="text-red-300">Erro: {selectedSession.error}</div>}
                  {selectedSession.recording_path && <div className="text-emerald-300/80 break-all text-xs">Gravação: {selectedSession.recording_path}</div>}
                </div>

                {/* Moments */}
                {moments.length > 0 && (
                  <div>
                    <div className="text-sm text-gray-300 mb-2">Momentos detectados</div>
                    <div className="space-y-1 max-h-32 overflow-auto">
                      {moments.map((m: any, i: number) => (
                        <div key={i} className="text-xs text-gray-400 flex justify-between">
                          <span>{m.time?.toFixed?.(1)}s - {m.end?.toFixed?.(1)}s • {m.type}</span>
                          <span>Intensidade: {m.intensity?.toFixed?.(4)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Suggested clips */}
                {clips.length > 0 && (
                  <div>
                    <div className="text-sm text-gray-300 mb-2">Sugestões de corte</div>
                    <div className="space-y-1 max-h-32 overflow-auto">
                      {clips.map((c: any, i: number) => (
                        <div key={i} className="text-xs text-gray-400 flex justify-between">
                          <span>{c.start_sec?.toFixed?.(1)}s - {c.end_sec?.toFixed?.(1)}s • {c.title}</span>
                          <span>Score: {c.score}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Export clip */}
                {selectedSession.recording_path && (
                  <div className="space-y-2 border-t border-border/40 pt-3">
                    <div className="text-sm text-gray-300">Exportar corte da gravação</div>
                    <div className="grid grid-cols-2 gap-2">
                      <Field label="Início (s)">
                        <Input type="number" step="1" min="0" value={exportStart} onChange={e => setExportStart(Number(e.target.value))} />
                      </Field>
                      <Field label="Fim (s)">
                        <Input type="number" step="1" min="0" value={exportEnd} onChange={e => setExportEnd(Number(e.target.value))} />
                      </Field>
                    </div>
                    <Button onClick={exportClip} className="text-xs">Exportar clip</Button>
                  </div>
                )}
              </>
            )}
          </div>
        </Card>
      </div>

      <Card>
        <CardHeader title="Como funciona" subtitle="Captura e análise de lives" />
        <div className="p-4 text-xs text-gray-400 space-y-2">
          <p>1. <strong>Captura:</strong> FFmpeg grava a transmissão em segmentos (buffer circular).</p>
          <p>2. <strong>Buffer:</strong> Mantém os últimos N minutos em disco, removendo segmentos antigos.</p>
          <p>3. <strong>Análise:</strong> Thread independente analisa áudio (intensidade) e sugere cortes.</p>
          <p>4. <strong>Independência:</strong> Se a análise falhar, a gravação continua normalmente.</p>
          <p>5. <strong>Exportação:</strong> Após parar, mescle segmentos e exporte clipes selecionados.</p>
          <p className="text-amber-300/80">Nota: Requer FFmpeg no PATH e URL de stream acessível. Transmissões privadas/DRM não são suportadas.</p>
        </div>
      </Card>
    </div>
  )
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className="block"><div className="text-sm text-gray-300 mb-1.5">{label}</div>{children}</label>
}
