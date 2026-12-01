import { render, screen } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import ErrorBoundary from '../components/ErrorBoundary'

function Boom() {
  throw new Error('boom')
  return null
}

describe('ErrorBoundary', () => {
  it('renders fallback UI when child throws', () => {
    // Suppress console.error noise
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {})
    render(
      <ErrorBoundary>
        <Boom />
      </ErrorBoundary>
    )
    expect(screen.getByText(/Algo deu errado/i)).toBeInTheDocument()
    spy.mockRestore()
  })
})
