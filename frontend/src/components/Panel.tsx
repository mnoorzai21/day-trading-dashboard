import type { ReactNode } from 'react'

interface PanelProps {
  title: string
  area: string // matches a name in the CSS grid-template-areas
  children?: ReactNode
}

export function Panel({ title, area, children }: PanelProps) {
  return (
    <section className="panel" style={{ gridArea: area }} aria-label={title}>
      <h2 className="panel-header">{title}</h2>
      <div className="panel-body">{children}</div>
    </section>
  )
}
