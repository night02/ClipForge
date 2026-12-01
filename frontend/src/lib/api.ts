export type ApiError = { detail?: string; message?: string }

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(init?.headers || {}),
    },
  })
  if (!res.ok) {
    let msg = `HTTP ${res.status}`
    try {
      const data = (await res.json()) as ApiError
      msg = data.detail || data.message || msg
    } catch {}
    throw new Error(msg)
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export const api = {
  health: () => request<any>('/api/health'),
  getWhatsNew: () => request<{ entries: { version: string; body: string }[] }>('/api/system/whats-new'),
  getCrashReports: () => request<{ reports: { name: string; created_at: string }[] }>('/api/system/crash-reports'),
  clearCrashReports: () => request<any>('/api/system/crash-reports', { method: 'DELETE' }),
  getProjects: () => request<any[]>('/api/projects'),
  createProject: (payload: any) => request<any>('/api/projects', { method: 'POST', body: JSON.stringify(payload) }),
  getVideos: (projectId?: number) => request<any[]>(`/api/videos${projectId ? `?project_id=${projectId}` : ''}`),
  uploadVideo: async (projectId: number, file: File) => {
    const fd = new FormData()
    fd.append('project_id', String(projectId))
    fd.append('file', file)
    return request<any>('/api/videos/upload', { method: 'POST', body: fd })
  },
  validateUrl: (url: string) => request<any>('/api/urls/validate', { method: 'POST', body: JSON.stringify({ url }) }),
  importFromUrl: (projectId: number, url: string, maxHeight: number = 1080) => request<any>('/api/videos/import-url', { method: 'POST', body: JSON.stringify({ project_id: projectId, url, max_height: maxHeight }) }),
  getJobs: () => request<any[]>('/api/jobs?limit=50'),
  getJob: (id: number) => request<any>(`/api/jobs/${id}`),
  generateClips: (payload: any) => request<any>('/api/jobs/generate-clips', { method: 'POST', body: JSON.stringify(payload) }),
  cancelJob: (id: number) => request<any>(`/api/jobs/${id}/cancel`, { method: 'POST' }),
  getClips: (projectId?: number) => request<any[]>(`/api/clips${projectId ? `?project_id=${projectId}` : ''}`),
  diarizeTranscript: (videoId: number) => request<any>(`/api/videos/${videoId}/diarize`, { method: 'POST' }),
  getTranscript: (videoId: number) => request<any>(`/api/videos/${videoId}/transcript`),
  renderClip: (id: number, payload?: any) => request<any>(`/api/clips/${id}/render`, { method: 'POST', body: JSON.stringify(payload || {}) }),
  analyzeClipFaces: (id: number) => request<any>(`/api/clips/${id}/face-analysis`),
  getVideoInfo: (id: number) => request<any>(`/api/editor/video/${id}/info`),
  getVideoStreamUrl: (id: number) => `/api/editor/video/${id}`,
  getMediaLibrary: () => request<{ items: any[]; total: number }>('/api/media/library'),
  deleteMediaFile: (path: string) => request<any>(`/api/media/file?path=${encodeURIComponent(path)}`, { method: 'DELETE' }),
  splitClip: (id: number, splitAt: number) => request<any>(`/api/editor/clips/${id}/split`, { method: 'POST', body: JSON.stringify({ split_at_sec: splitAt }) }),
  trimClip: (id: number, start: number, end: number) => request<any>(`/api/editor/clips/${id}/trim`, { method: 'POST', body: JSON.stringify({ start_sec: start, end_sec: end }) }),
  getFrameUrl: (clipId: number, timeSec: number) => `/api/editor/clips/${clipId}/frame?time_sec=${timeSec}`,
  getSubtitleStyles: () => request<any>('/api/subtitles/styles'),
  getClipSubtitles: (id: number, style: string = 'classic') => request<string>(`/api/clips/${id}/subtitles?style=${encodeURIComponent(style)}`),
  getPresets: () => request<any[]>('/api/presets'),
  createPreset: (payload: any) => request<any>('/api/presets', { method: 'POST', body: JSON.stringify(payload) }),
  deletePreset: (id: number) => request<any>(`/api/presets/${id}`, { method: 'DELETE' }),
  queuePublish: (payload: any) => request<any>('/api/publish/queue', { method: 'POST', body: JSON.stringify(payload) }),
  getPublishQueue: () => request<any[]>('/api/publish/queue'),
  runPublish: (id: number) => request<any>(`/api/publish/queue/${id}/run`, { method: 'POST' }),
  retryPublish: (id: number) => request<any>(`/api/publish/queue/${id}/retry`, { method: 'POST' }),
  cancelPublish: (id: number) => request<any>(`/api/publish/queue/${id}/cancel`, { method: 'POST' }),
  getAISettings: () => request<any>('/api/settings/ai'),
  saveAISettings: (payload: any) => request<any>('/api/settings/ai', { method: 'PUT', body: JSON.stringify(payload) }),
  testAISettings: () => request<any>('/api/settings/ai/test', { method: 'POST' }),
  listAIModels: () => request<{ models: string[] }>('/api/settings/ai/models'),
  getSocialPlatforms: () => request<any>('/api/social/platforms'),
  getSocialAccounts: (platform?: string) => request<any[]>(`/api/social/accounts${platform ? `?platform=${platform}` : ''}`),
  createSocialAccount: (payload: any) => request<any>('/api/social/accounts', { method: 'POST', body: JSON.stringify(payload) }),
  deleteSocialAccount: (id: number) => request<any>(`/api/social/accounts/${id}`, { method: 'DELETE' }),
  testSocialAccount: (id: number) => request<any>(`/api/social/accounts/${id}/test`, { method: 'POST' }),
  refreshSocialAccount: (id: number) => request<any>(`/api/social/accounts/${id}/refresh`, { method: 'POST' }),
  getOAuthConfig: (platform: string) => request<any>(`/api/social/oauth/${platform}/config`),
  saveOAuthConfig: (platform: string, payload: any) => request<any>(`/api/social/oauth/${platform}/config`, { method: 'PUT', body: JSON.stringify(payload) }),
  getOAuthUrl: (platform: string) => request<{ url: string; state: string; redirect_uri: string }>(`/api/social/oauth/${platform}/url`),
  createBatch: (payload: any) => request<any>('/api/batches', { method: 'POST', body: JSON.stringify(payload) }),
  getBatches: () => request<any[]>('/api/batches'),
  getBatch: (id: number) => request<any>(`/api/batches/${id}`),
  pauseBatch: (id: number) => request<any>(`/api/batches/${id}/pause`, { method: 'POST' }),
  resumeBatch: (id: number) => request<any>(`/api/batches/${id}/resume`, { method: 'POST' }),
  cancelBatch: (id: number) => request<any>(`/api/batches/${id}/cancel`, { method: 'POST' }),
  cancelJobCooperative: (id: number) => request<any>(`/api/jobs/${id}/cancel-cooperative`, { method: 'POST' }),
  getSystemResources: () => request<any>('/api/system/resources'),
  getLivePlatforms: () => request<any>('/api/live/platforms'),
  startLive: (payload: any) => request<any>('/api/live/start', { method: 'POST', body: JSON.stringify(payload) }),
  stopLive: (id: number) => request<any>(`/api/live/${id}/stop`, { method: 'POST' }),
  getLiveSessions: () => request<any[]>('/api/live/sessions'),
  getLiveSession: (id: number) => request<any>(`/api/live/${id}`),
  deleteLiveSession: (id: number) => request<any>(`/api/live/${id}`, { method: 'DELETE' }),
  getLiveSegments: (id: number) => request<any>(`/api/live/${id}/segments`),
  exportLiveClip: (id: number, start: number, end: number) => request<any>(`/api/live/${id}/export-clip`, { method: 'POST', body: JSON.stringify({ start_sec: start, end_sec: end }) }),
  getLiveCaptureStats: () => request<any>('/api/live/capture-stats'),
  getActiveLiveSessions: () => request<any[]>('/api/live/active'),
}
