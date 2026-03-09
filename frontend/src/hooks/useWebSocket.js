import { useEffect, useRef } from 'react'

export function useWebSocket(url, onMessage) {
  const wsRef = useRef(null)

  useEffect(() => {
    const connect = () => {
      const ws = new WebSocket(url)
      ws.onopen = () => console.log('[WS] Connected:', url)
      ws.onmessage = (ev) => {
        try { onMessage(JSON.parse(ev.data)) } catch {}
      }
      ws.onclose = () => setTimeout(connect, 3000)
      ws.onerror = () => ws.close()
      wsRef.current = ws
    }
    connect()
    return () => wsRef.current?.close()
  }, [url])

  return wsRef
}
