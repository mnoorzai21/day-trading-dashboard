// Catches errors from the chart, so one bad dataset shows a message in the chart panel
// instead of taking down the whole dashboard. Switching symbol or timeframe tries again.

import { Component, type ErrorInfo, type ReactNode } from 'react'

interface Props {
  resetKey: string // when this changes (new symbol or timeframe), the chart gets another try
  children: ReactNode
}

interface State {
  error: Error | null
  key: string
}

export class ChartErrorBoundary extends Component<Props, State> {
  state: State = { error: null, key: this.props.resetKey }

  static getDerivedStateFromError(error: Error): Partial<State> {
    return { error }
  }

  static getDerivedStateFromProps(props: Props, state: State): Partial<State> | null {
    return props.resetKey !== state.key ? { error: null, key: props.resetKey } : null
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Chart error:', error, info.componentStack)
  }

  render() {
    if (this.state.error) {
      return (
        <p className="chart-message" role="alert">
          The chart couldn’t draw this data: {this.state.error.message}
        </p>
      )
    }
    return this.props.children
  }
}
