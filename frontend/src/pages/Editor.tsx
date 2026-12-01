import { useEffect, useRef, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Button, Card, CardHeader, Input, Select, Skeleton } from '../components/ui'
import { toast } from '../lib/toast'

export default function Editor() {
  const [clips, setClips] = useState<any[]>([])
  const [selectedClip, setSelectedClip] = useState<any>(null)
  const [videoInfo, setVideoInfo] = useState<any>(null)
  const [err, setErr] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [playing, setPlaying] = useState(false)
  const [currentTime, setCurrentTime] = useState(0)
  const [trimStart, setTrimStart] = useState(0)
  const [trimEnd, setTrimEnd] = useState(0)
  const [saving, setSaving] = useState(false)
  const [loading, setLoading] = useState(true)
  const [transcript, setTranscript] = useState<any>(null)
  const [canUndo, setCanUndo] = useState(false)
  const [canRedo, setCanRedo] = useState(false)
  const trimHistoryRef = useRef<{ start: number; end: number }[]>([])
  const trimHistoryIdxRef = useRef(-1)
  const [transcriptLoading, setTranscriptLoading] = useState(false)
  const [transcriptError, setTranscriptError] = useState<string | null>(null)
  const [transcriptQuery, setTranscriptQuery] = useState('')
  const videoRef = useRef<HTMLVideoElement>(null)

  async function load() {
    try {
      const c = await api.getClips()
      setClips(c)
      setErr(null)
    } catch (e: any) { setErr(e.message) }
    finally { setLoading(false) }
  }
  useEffect(() => { load() }, [])

  async function selectClip(clip: any) {
    setSelectedClip(clip)
    setTrimStart(clip.start_sec)
    setTrimEnd(clip.end_sec)
    setCurrentTime(0)
    setMsg(null)
    // Reset undo/redo history
    trimHistoryRef.current = [{ start: clip.start_sec, end: clip.end_sec }]
    trimHistoryIdxRef.current = 0
    setCanUndo(false)
    setCanRedo(false)
    setTranscript(null)
    setTranscriptQuery('')
    setTranscriptError(null)
    setTranscriptLoading(true)
    try {
      if (clip.video_id) {
        const info = await api.getVideoInfo(clip.video_id)
        setVideoInfo(info)
        const t = await api.getTranscript(clip.video_id)
        setTranscript(t)
      }
    } catch (e: any) {
      // Transcrição pode não existir ainda para o vídeo selecionado
      setTranscriptError(e?.message || 'Transcrição indisponível')
    } finally {
      setTranscriptLoading(false)
    }
  }

  // Atalhos de teclado: Espaço = play/pause, setas = seek
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (!selectedClip) return
      const target = e.target as HTMLElement | null
      if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.tagName === 'SELECT')) return
      if (e.code === 'Space') { e.preventDefault(); togglePlay() }
      else if (e.code === 'ArrowLeft') { e.preventDefault(); seekTo(Math.max(selectedClip.start_sec, (videoRef.current?.currentTime || selectedClip.start_sec) - 5)) }
      else if (e.code === 'ArrowRight') { e.preventDefault(); seekTo(Math.min(selectedClip.end_sec, (videoRef.current?.currentTime || selectedClip.start_sec) + 5)) }
      else if (e.code === 'Home') { e.preventDefault(); seekTo(selectedClip.start_sec) }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [selectedClip?.id]) // eslint-disable-line react-hooks/exhaustive-deps

  const selectedId = selectedClip?.id ?? null

  // Ao selecionar um corte, posiciona o player no início do corte (pré-visualização)
  useEffect(() => {
    if (!selectedClip) return
    const v = videoRef.current
    if (v) { v.currentTime = selectedClip.start_sec }
    setCurrentTime(0)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId])

  async function togglePlay() {
    const v = videoRef.current
    if (!v) return
    if (v.paused) { v.play(); setPlaying(true) }
    else { v.pause(); setPlaying(false) }
  }

  function seekTo(time: number) {
    const v = videoRef.current
    if (!v) return
    v.currentTime = time
    setCurrentTime(time)
  }

  async function saveTrim() {
    if (!selectedClip) return
    setSaving(true); setErr(null); setMsg(null)
    try {
      await api.trimClip(selectedClip.id, trimStart, trimEnd)
      setMsg('Corte atualizado.')
      toast.success('Corte atualizado.')
      await load()
      // Update selected clip
      const updated = (await api.getClips()).find((c: any) => c.id === selectedClip.id)
      if (updated) setSelectedClip(updated)
    } catch (e: any) { setErr(e.message); toast.error(e.message || 'Falha ao salvar trim') }
    finally { setSaving(false) }
  }

  async function splitAtPlayhead() {
    if (!selectedClip) return
    const splitTime = selectedClip.start_sec + currentTime
    if (splitTime <= selectedClip.start_sec || splitTime >= selectedClip.end_sec) {
      setErr('Posicione o playhead dentro do corte para dividir.')
      return
    }
    try {
      const r = await api.splitClip(selectedClip.id, splitTime)
      setMsg(`Corte dividido em 2 partes.`)
      toast.success('Corte dividido em 2 partes.')
      await load()
      setSelectedClip(null)
    } catch (e: any) { setErr(e.message); toast.error(e.message || 'Falha ao dividir corte') }
  }

  function pushTrimHistory(start: number, end: number) {
    const stack = trimHistoryRef.current
    const idx = trimHistoryIdxRef.current
    const base = stack.slice(0, idx + 1)
    if (base.length > 0) {
      const last = base[base.length - 1]
      if (last.start === start && last.end === end) return
    }
    base.push({ start, end })
    trimHistoryRef.current = base
    trimHistoryIdxRef.current = base.length - 1
    setCanUndo(base.length > 1)
    setCanRedo(false)
  }

  function undoTrim() {
    const idx = trimHistoryIdxRef.current
    if (idx <= 0) return
    const newIdx = idx - 1
    trimHistoryIdxRef.current = newIdx
    const v = trimHistoryRef.current[newIdx]
    setTrimStart(v.start)
    setTrimEnd(v.end)
    setCanUndo(newIdx > 0)
    setCanRedo(true)
  }

  function redoTrim() {
    const idx = trimHistoryIdxRef.current
    if (idx >= trimHistoryRef.current.length - 1) return
    const newIdx = idx + 1
    trimHistoryIdxRef.current = newIdx
    const v = trimHistoryRef.current[newIdx]
    setTrimStart(v.start)
    setTrimEnd(v.end)
    setCanUndo(newIdx > 0)
    setCanRedo(newIdx < trimHistoryRef.current.length - 1)
  }
  const clipDuration = selectedClip ? selectedClip.end_sec - selectedClip.start_sec : 0
  const videoDuration = videoInfo?.duration_sec || 0
  const previewSrc = selectedClip
    ? selectedClip.output_path
      ? `/api/media/file?path=${encodeURIComponent(selectedClip.output_path)}`
      : api.getVideoStreamUrl(selectedClip.video_id)
    : null

  const filteredSegs = (transcript?.segments || []).filter(
    (s: any) => !transcriptQuery || String(s.text || '').toLowerCase().includes(transcriptQuery.trim().toLowerCase())
  )

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Editor</h1>
        <p className="text-gray-400 mt-1">Player, timeline, trim e split de clipes.</p>
      </div>

      {err && <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{err}</div>}
      {msg && <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-200">{msg}</div>}

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        {/* Clip list */}
        <Card className="xl:col-span-1">
          <CardHeader title="Clipes" subtitle="Selecione para editar" />
          <div className="p-3 space-y-2 max-h-[500px] overflow-auto">
            {loading && Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-14" />)}
            {!loading && clips.length === 0 && <div className="text-sm text-gray-400">Nenhum corte. Gere cortes primeiro.</div>}
            {!loading && clips.filter(c => c.status !== 'split').map(c => (
              <button
                key={c.id}
                onClick={() => selectClip(c)}
                className={`w-full text-left p-3 rounded-xl border transition ${selectedClip?.id === c.id ? 'border-accent/50 bg-accent/10' : 'border-border/50 bg-white/[0.02] hover:bg-white/5'}`}
              >
                <div className="text-sm text-white font-medium truncate">{c.title}</div>
                <div className="text-xs text-gray-400">{c.start_sec?.toFixed(1)}s - {c.end_sec?.toFixed(1)}s ({(c.end_sec - c.start_sec).toFixed(1)}s)</div>
              </button>
            ))}
          </div>
        </Card>

        {/* Player + Timeline */}
        <Card className="xl:col-span-2">
          <CardHeader title="Player" subtitle={selectedClip ? selectedClip.title : 'Selecione um corte'} />
          <div className="p-4 space-y-4">
            {selectedClip ? (
              <>
                <div className="relative bg-black rounded-xl overflow-hidden aspect-video">
                  {previewSrc ? (
                    <video
                      key={selectedClip.id}
                      ref={videoRef}
                      src={previewSrc}
                      className="w-full h-full object-contain"
                      onTimeUpdate={e => setCurrentTime((e.target as HTMLVideoElement).currentTime - selectedClip.start_sec)}
                      onPlay={() => setPlaying(true)}
                      onPause={() => setPlaying(false)}
                      preload="metadata"
                    />
                  ) : (
                    <div className="w-full h-full grid place-items-center text-sm text-gray-500">Preview indisponível.</div>
                  )}
                  {selectedClip.output_path && <div className="absolute top-2 right-2"><Badge tone="ok">Renderizado</Badge></div>}
                  <div className="absolute bottom-2 left-2 text-xs text-white bg-black/60 px-2 py-1 rounded">
                    {currentTime.toFixed(2)}s / {clipDuration.toFixed(2)}s
                  </div>
                </div>

                {/* Controls */}
                <div className="flex items-center gap-3">
                  <Button variant="ghost" onClick={togglePlay} className="text-xs">{playing ? '⏸ Pausar' : '▶ Play'}</Button>
                  <Button variant="ghost" onClick={() => seekTo(0)} className="text-xs">⏮ Início</Button>
                  <Button variant="ghost" onClick={undoTrim} disabled={!canUndo} className="text-xs">↶ Desfazer</Button>
                  <Button variant="ghost" onClick={redoTrim} disabled={!canRedo} className="text-xs">↷ Refazer</Button>
                  <Button variant="ghost" onClick={splitAtPlayhead} className="text-xs">✂ Dividir aqui</Button>
                  <div className="flex-1" />
                  <span className="text-xs text-gray-400">Vídeo: {videoDuration.toFixed(1)}s total</span>
                </div>

                {/* Timeline */}
                <div className="space-y-2">
                  <div className="text-xs text-gray-400">Timeline do corte</div>
                  <div className="relative h-12 bg-[#0B1222] rounded-lg border border-border/60 overflow-hidden">
                    {/* Full video bar */}
                    <div className="absolute inset-0 bg-white/5" />
                    {/* Clip region */}
                    {videoDuration > 0 && (
                      <div
                        className="absolute top-0 bottom-0 bg-accent/30 border-x-2 border-accent"
                        style={{
                          left: `${(selectedClip.start_sec / videoDuration) * 100}%`,
                          width: `${(clipDuration / videoDuration) * 100}%`,
                        }}
                      />
                    )}
                    {/* Playhead */}
                    {videoDuration > 0 && (
                      <div
                        className="absolute top-0 bottom-0 w-0.5 bg-red-500"
                        style={{ left: `${((selectedClip.start_sec + currentTime) / videoDuration) * 100}%` }}
                      />
                    )}
                  </div>
                  <div className="flex justify-between text-xs text-gray-500">
                    <span>0s</span>
                    <span>{videoDuration.toFixed(1)}s</span>
                  </div>
                </div>

                {/* Transcript with search + click-to-seek */}
                {transcriptLoading && (
                  <div className="text-sm text-gray-400 py-6 text-center border border-dashed border-border/70 rounded-xl">Carregando transcrição...</div>
                )}
                {!transcriptLoading && transcriptError && (
                  <div className="text-sm text-gray-400 py-6 text-center border border-dashed border-border/70 rounded-xl">Transcrição ainda não disponível para este vídeo.</div>
                )}
                {!transcriptLoading && !transcriptError && transcript?.segments?.length > 0 && (
                  <div className="space-y-2">
                    <Input
                      aria-label="Buscar na transcrição"
                      placeholder="Buscar fala..."
                      value={transcriptQuery}
                      onChange={e => setTranscriptQuery(e.target.value)}
                      className="max-w-sm"
                    />
                    <div className="max-h-56 overflow-auto rounded-xl border border-border/60 bg-[#0B1222]/60 p-2 space-y-1">
                      {filteredSegs.length === 0 && <div className="text-xs text-gray-400 p-2">Nenhum trecho encontrado.</div>}
                      {filteredSegs.map((s: any) => (
                        <button
                          key={s.id}
                          type="button"
                          onClick={() => seekTo(s.start_sec)}
                          className="w-full text-left px-2 py-1.5 rounded-lg border border-transparent hover:border-border/60 hover:bg-white/5 transition"
                        >
                          <span className="text-xs text-gray-400 mr-2">{s.start_sec.toFixed(1)}s</span>
                          <span className="text-sm text-gray-200">{s.speaker ? `${s.speaker}: ` : ''}{s.text}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {/* Trim controls */}
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  <Field label="Início (s)">
                    <Input type="number" step="0.1" min="0" value={trimStart} onChange={e => { const v = Number(e.target.value); setTrimStart(v); pushTrimHistory(v, trimEnd) }} />
                  </Field>
                  <Field label="Fim (s)">
                    <Input type="number" step="0.1" min="0" value={trimEnd} onChange={e => { const v = Number(e.target.value); setTrimEnd(v); pushTrimHistory(trimStart, v) }} />
                  </Field>
                  <Field label="Duração">
                    <Input value={`${(trimEnd - trimStart).toFixed(2)}s`} disabled />
                  </Field>
                  <div className="flex items-end">
                    <Button onClick={saveTrim} disabled={saving} className="w-full text-xs">{saving ? 'Salvando...' : 'Aplicar trim'}</Button>
                  </div>
                </div>

                {/* Quick trim buttons */}
                <div className="flex flex-wrap gap-2">
                  <Button variant="ghost" onClick={() => { const v = Math.max(0, trimStart - 0.5); setTrimStart(v); pushTrimHistory(v, trimEnd) }} className="text-xs">-0.5s início</Button>
                  <Button variant="ghost" onClick={() => { const v = trimStart + 0.5; setTrimStart(v); pushTrimHistory(v, trimEnd) }} className="text-xs">+0.5s início</Button>
                  <Button variant="ghost" onClick={() => { const v = Math.max(trimStart + 0.5, trimEnd - 0.5); setTrimEnd(v); pushTrimHistory(trimStart, v) }} className="text-xs">-0.5s fim</Button>
                  <Button variant="ghost" onClick={() => { const v = trimEnd + 0.5; setTrimEnd(v); pushTrimHistory(trimStart, v) }} className="text-xs">+0.5s fim</Button>
                </div>

                {/* Properties */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <Field label="Proporção">
                    <Select value={selectedClip.aspect} onChange={e => {}} disabled>
                      <option value={selectedClip.aspect}>{selectedClip.aspect}</option>
                    </Select>
                    <p className="text-xs text-gray-500 mt-1">Altere via render na página Cortes.</p>
                  </Field>
                  <Field label="Estilo de legenda">
                    <Select value={selectedClip.subtitle_style || 'classic'} onChange={e => {}} disabled>
                      <option value={selectedClip.subtitle_style || 'classic'}>{selectedClip.subtitle_style || 'classic'}</option>
                    </Select>
                    <p className="text-xs text-gray-500 mt-1">Altere via render na página Cortes.</p>
                  </Field>
                </div>
              </>
            ) : (
              <div className="text-sm text-gray-400 py-12 text-center border border-dashed border-border/70 rounded-xl">
                Selecione um corte na lista para editar.
              </div>
            )}
          </div>
        </Card>
      </div>
    </div>
  )
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className="block"><div className="text-sm text-gray-300 mb-1.5">{label}</div>{children}</label>
}
