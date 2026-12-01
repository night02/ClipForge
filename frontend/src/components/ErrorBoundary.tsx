import { Component, type ErrorInfo, type ReactNode } from 'react'
import { Button } from './ui'

interface Props { children: ReactNode; fallback?: ReactNode }
interface State { hasError: boolean; error: Error | null }

export default class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = { hasError: false, error: null }
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('ErrorBoundary caught:', error, info)
  }

  reset = () => this.setState({ hasError: false, error: null })

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) return this.props.fallback
      return (
        <div className="min-h-[60vh] grid place-items-center p-6">
          <div className="max-w-md w-full rounded-2xl border border-red-500/30 bg-red-500/10 p-6 text-center space-y-4">
            <h2 className="text-lg font-semibold text-white">Algo deu errado</h2>
            <p className="text-sm text-gray-300">
              A interface encontrou um erro inesperado. Tente recarregar a página.
            </p>
            {this.state.error && (
              <pre className="text-xs text-red-200/80 bg-black/30 rounded-lg p-3 text-left overflow-auto max-h-40">
                {this.state.error.message}
              </pre>
            )}
            <div className="flex items-center justify-center gap-3">
              <Button onClick={this.reset}>Tentar novamente</Button>
              <Button variant="ghost" onClick={() => window.location.reload()}>Recarregar página</Button>
            </div>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}
