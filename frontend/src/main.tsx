import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'

function App() {
  const [status, setStatus] = useState('Checking...')

  useEffect(() => {
    async function checkHealth() {
      try {
        const response = await fetch('/health')
        const healthy = response.ok && (await response.json()).status === 'ok'
        setStatus(healthy ? 'Connected' : 'Unavailable')
      } catch {
        setStatus('Unavailable')
      }
    }
    void checkHealth()
  }, [])

  return (
    <main>
      <h1>VeriTrace AI</h1>
      <p role="status">Backend: {status}</p>
    </main>
  )
}

createRoot(document.getElementById('root')!).render(<App />)
