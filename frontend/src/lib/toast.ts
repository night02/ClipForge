export type ToastKind = 'success' | 'error' | 'info'

export type Toast = {
  id: number
  kind: ToastKind
  text: string
}

let toasts: Toast[] = []
const listeners = new Set<(t: Toast[]) => void>()
let nextId = 1
let timer: ReturnType<typeof setTimeout> | null = null

function emit() {
  for (const l of listeners) l([...toasts])
}

export function subscribeToasts(listener: (t: Toast[]) => void) {
  listeners.add(listener)
  return () => { listeners.delete(listener) }
}

export function getToasts() {
  return toasts
}

export function dismissToast(id: number) {
  toasts = toasts.filter((t) => t.id !== id)
  emit()
}

export function pushToast(kind: ToastKind, text: string) {
  const id = nextId++
  toasts = [...toasts, { id, kind, text }]
  emit()
  if (timer) clearTimeout(timer)
  timer = setTimeout(() => dismissToast(id), 4500)
}

export const toast = {
  success: (text: string) => pushToast('success', text),
  error: (text: string) => pushToast('error', text),
  info: (text: string) => pushToast('info', text),
}
