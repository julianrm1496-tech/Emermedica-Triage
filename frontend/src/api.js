const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

async function post(path, body) {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Error desconocido' }))
    throw new Error(err.detail || `Error ${res.status}`)
  }
  return res.json()
}

export const api = {
  chat: (sessionId, message) => post('/chat', { session_id: sessionId, message }),
  triage: (sessionId) => post('/triage', { session_id: sessionId }),
  atencion: (sessionId) => post('/atencion', { session_id: sessionId }),
}
