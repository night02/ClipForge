import { describe, it, expect } from 'vitest'
import { pushToast, getToasts, dismissToast } from '../lib/toast'

describe('toast', () => {
  it('pushes and dismisses toasts', () => {
    const before = getToasts().length
    pushToast('success', 'ok')
    expect(getToasts().length).toBe(before + 1)
    const id = getToasts()[getToasts().length - 1].id
    dismissToast(id)
    expect(getToasts().find(t => t.id === id)).toBeUndefined()
  })
})
