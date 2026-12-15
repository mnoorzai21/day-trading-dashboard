import type { ReactNode } from 'react'

interface PanelProps {
  title: string
  children?: ReactNode
}

/** A titled box. Its size comes from the resizable layout around it. */
export function Panel({ title, children }: PanelProps) {
  return (
    <section className="panel" aria-label={title}>
      <h2 className="panel-header">{title}</h2>
      <div className="panel-body">{children}</div>
    </section>
  )
}
