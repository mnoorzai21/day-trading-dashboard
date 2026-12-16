import { useEffect, useState } from 'react'
import { fetchNews, type NewsFeed } from '../api/news'

/** The backend saves articles as they arrive; asking every 15 s shows them soon after. */
export const NEWS_POLL_MS = 15_000

/** Polls one symbol's news (or the market's, for null). Switching restarts for the new one. */
export function useNews(symbol: string | null): { feed: NewsFeed | null; offline: boolean } {
  // Tagged with what it's for, so a switch never shows the previous symbol's news
  const [result, setResult] = useState<{ key: string; feed: NewsFeed } | null>(null)
  const [offline, setOffline] = useState(false)
  const key = symbol ?? '*'

  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined

    async function poll() {
      try {
        const feed = await fetchNews(symbol, controller.signal)
        setResult({ key, feed })
        setOffline(false)
      } catch {
        if (controller.signal.aborted) return
        setOffline(true)
      }
      timer = setTimeout(() => void poll(), NEWS_POLL_MS)
    }

    void poll()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [symbol, key])

  return { feed: result?.key === key ? result.feed : null, offline }
}
