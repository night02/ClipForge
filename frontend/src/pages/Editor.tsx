import { useEffect, useRef, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Button, Card, CardHeader, Input, Select } from '../components/ui'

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
  const videoRef = useRef<HTMLVideoElement>(null)

  async function load() {
    try {
      const c = await api.getClips()
      setClips(c)
      setErr(null)
    } catch (e: any) { setErr(e.message) }
  }
  useEffect(() => { load() }, [])

  async function selectClip(clip: any) {
    setSelectedClip(clip)
    setTrimStart(clip.start_sec)
    setTrimEnd(clip.end_sec)
    setCurrentTime(0)
    setMsg(null)
    try {
      if (clip.video_id) {
        const info = await api.getVideoInfo(clip.video_id)
        setVideoInfo(info)
      }
    } catch (e: any) { setErr(e.message) }
  }

  function togglePlay() {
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
      await load()
      // Update selected clip
      const updated = (await api.getClips()).find((c: any) => c.id === selectedClip.id)
      if (updated) setSelectedClip(updated)
    } catch (e: any) { setErr(e.message) }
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
      await load()
      setSelectedClip(null)
    } catch (e: any) { setErr(e.message) }
  }

  const clipDuration = selectedClip ? selectedClip.end_sec - selectedClip.start_sec : 0
  const videoDuration = videoInfo?.duration_sec || 0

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
            {clips.length === 0 && <div className="text-sm text-gray-400">Nenhum corte. Gere cortes primeiro.</div>}
            {clips.filter(c => c.status !== 'split').map(c => (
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
                  <video
                    ref={videoRef}
                    src={api.getVideoStreamUrl(selectedClip.video_id)}
                    className="w-full h-full object-contain"
                    onTimeUpdate={e => setCurrentTime((e.target as HTMLVideoElement).currentTime - selectedClip.start_sec)}
                    onPlay={() => setPlaying(true)}
                    onPause={() => setPlaying(false)}
                    preload="metadata"
                  />
                  <div className="absolute bottom-2 left-2 text-xs text-white bg-black/60 px-2 py-1 rounded">
                    {currentTime.toFixed(2)}s / {clipDuration.toFixed(2)}s
                  </div>
                </div>

                {/* Controls */}
                <div className="flex items-center gap-3">
                  <Button variant="ghost" onClick={togglePlay} className="text-xs">{playing ? '⏸ Pausar' : '▶ Play'}</Button>
                  <Button variant="ghost" onClick={() => seekTo(0)} className="text-xs">⏮ Início</Button>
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

                {/* Trim controls */}
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  <Field label="Início (s)">
                    <Input type="number" step="0.1" min="0" value={trimStart} onChange={e => setTrimStart(Number(e.target.value))} />
                  </Field>
                  <Field label="Fim (s)">
                    <Input type="number" step="0.1" min="0" value={trimEnd} onChange={e => setTrimEnd(Number(e.target.value))} />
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
                  <Button variant="ghost" onClick={() => setTrimStart(Math.max(0, trimStart - 0.5))} className="text-xs">-0.5s início</Button>
                  <Button variant="ghost" onClick={() => setTrimStart(trimStart + 0.5)} className="text-xs">+0.5s início</Button>
                  <Button variant="ghost" onClick={() => setTrimEnd(Math.max(trimStart + 0.5, trimEnd - 0.5))} className="text-xs">-0.5s fim</Button>
                  <Button variant="ghost" onClick={() => setTrimEnd(trimEnd + 0.5)} className="text-xs">+0.5s fim</Button>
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
