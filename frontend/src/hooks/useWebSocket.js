import { useState, useEffect, useRef } from 'react'

const WS_BASE = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
const WS_HOST = `${WS_BASE}//${window.location.host}`

export function useWebSocket(path, onMessage) {
  const wsRef = useRef(null)
  const [connected, setConnected] = useState(false)

  useEffect(() => {
    const token = localStorage.getItem('access_token')
    const url = `${WS_HOST}${path}${token ? `?token=${token}` : ''}`
    
    const connect = () => {
      const ws = new WebSocket(url)
      wsRef.current = ws

      ws.onopen = () => setConnected(true)
      ws.onclose = () => {
        setConnected(false)
        setTimeout(connect, 3000) // Reconnect
      }
      ws.onerror = () => ws.close()
      ws.onmessage = (e) => {
        try {
          const data = JSON.parse(e.data)
          onMessage(data)
        } catch {}
      }
    }

    connect()
    return () => {
      if (wsRef.current) {
        wsRef.current.onclose = null
        wsRef.current.close()
      }
    }
  }, [path])

  return { connected }
}

