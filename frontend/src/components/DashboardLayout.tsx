// The dashboard's resizable layout. Every border between panels can be dragged (or moved with
// the keyboard), and each group saves its sizes to localStorage, so the layout comes back as
// you left it.

import type { ReactNode } from 'react'
import { Group, Panel as Pane, Separator, useDefaultLayout } from 'react-resizable-panels'

interface DashboardLayoutProps {
  watchlist: ReactNode
  chart: ReactNode
  sizing: ReactNode
  scanner: ReactNode
  level2: ReactNode
  tape: ReactNode
  news: ReactNode
}

function useSavedLayout(id: string) {
  return useDefaultLayout({ id: `dashboard:${id}`, storage: localStorage })
}

export function DashboardLayout({
  watchlist,
  chart,
  sizing,
  scanner,
  level2,
  tape,
  news,
}: DashboardLayoutProps) {
  const rows = useSavedLayout('rows')
  const columns = useSavedLayout('columns')
  const left = useSavedLayout('left-v2') // v2: a third pane, position size
  const right = useSavedLayout('right')

  return (
    <Group
      orientation="vertical"
      className="layout-group"
      defaultLayout={rows.defaultLayout}
      onLayoutChanged={rows.onLayoutChanged}
    >
      <Pane id="workspace" defaultSize="85" minSize="40">
        <Group
          orientation="horizontal"
          className="layout-group"
          defaultLayout={columns.defaultLayout}
          onLayoutChanged={columns.onLayoutChanged}
        >
          <Pane id="left" defaultSize="66" minSize="35">
            <Group
              orientation="vertical"
              className="layout-group"
              defaultLayout={left.defaultLayout}
              onLayoutChanged={left.onLayoutChanged}
            >
              <Pane id="watchlist" defaultSize="26" minSize="10">
                {watchlist}
              </Pane>
              <Separator className="resize-handle" />
              <Pane id="chart" defaultSize="60" minSize="30">
                {chart}
              </Pane>
              <Separator className="resize-handle" />
              <Pane id="sizing" defaultSize="14" minSize="8">
                {sizing}
              </Pane>
            </Group>
          </Pane>
          <Separator className="resize-handle" />
          <Pane id="right" defaultSize="34" minSize="20">
            <Group
              orientation="vertical"
              className="layout-group"
              defaultLayout={right.defaultLayout}
              onLayoutChanged={right.onLayoutChanged}
            >
              <Pane id="scanner" defaultSize="14" minSize="8">
                {scanner}
              </Pane>
              <Separator className="resize-handle" />
              <Pane id="level2" defaultSize="48" minSize="15">
                {level2}
              </Pane>
              <Separator className="resize-handle" />
              <Pane id="tape" defaultSize="48" minSize="15">
                {tape}
              </Pane>
            </Group>
          </Pane>
        </Group>
      </Pane>
      <Separator className="resize-handle" />
      <Pane id="news" defaultSize="15" minSize="8">
        {news}
      </Pane>
    </Group>
  )
}
