import { useState, useRef, useEffect } from 'react'
import { api } from './api'
import TriageCard from './components/TriageCard'

function nuevoSessionId() {
  return 'session-' + Math.random().toString(36).slice(2, 10)
}

export default function App() {
  const [sessionId] = useState(nuevoSessionId)
  const [mensajes, setMensajes] = useState([
    {
      role: 'assistant',
      content:
        'Hola, soy el asistente de enfermería digital de Emermédica. Cuénteme, ¿qué síntomas presenta el paciente?',
    },
  ])
  const [input, setInput] = useState('')
  const [cargando, setCargando] = useState(false)
  const [listoParaTriage, setListoParaTriage] = useState(false)
  const [triageResultado, setTriageResultado] = useState(null)
  const [atencionGenerada, setAtencionGenerada] = useState(null)
  const [error, setError] = useState(null)

  const scrollRef = useRef(null)

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
  }, [mensajes, cargando])

  async function enviarMensaje(e) {
    e.preventDefault()
    if (!input.trim() || cargando) return

    const texto = input.trim()
    setMensajes((m) => [...m, { role: 'user', content: texto }])
    setInput('')
    setCargando(true)
    setError(null)

    try {
      const resp = await api.chat(sessionId, texto)
      setMensajes((m) => [...m, { role: 'assistant', content: resp.reply }])
      setListoParaTriage(resp.listo_para_triage)
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }

  async function clasificarTriage() {
    setCargando(true)
    setError(null)
    try {
      const resultado = await api.triage(sessionId)
      setTriageResultado(resultado)
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }

  async function generarAtencion() {
    setCargando(true)
    setError(null)
    try {
      const atencion = await api.atencion(sessionId)
      setAtencionGenerada(atencion)
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }

  return (
    <div className="app-shell">
      <div className="brand-stripe" />
      <header className="app-header">
        <img src="/emermedica-logo.png" alt="Emermédica" className="brand-logo" />
        <div className="header-text">
          <h1>Asistente de Triage</h1>
          <p>Sesión {sessionId}</p>
        </div>
      </header>

      <div className="disclaimer-bar">
        Este asistente clasifica prioridad de atención y no reemplaza el diagnóstico de un profesional de la salud.
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="chat-area" ref={scrollRef}>
        {mensajes.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            {m.content}
          </div>
        ))}
        {cargando && <div className="loading-dots">Escribiendo…</div>}
      </div>

      {listoParaTriage && !triageResultado && (
        <div className="triage-ready-bar">
          <span>Ya hay información suficiente para clasificar el nivel de triage.</span>
          <button className="action-button" onClick={clasificarTriage} disabled={cargando}>
            Clasificar triage
          </button>
        </div>
      )}

      <TriageCard resultado={triageResultado} />

      {triageResultado && !atencionGenerada && (
        <div className="triage-ready-bar">
          <span>Generar la atención médica estructurada para este caso.</span>
          <button className="action-button" onClick={generarAtencion} disabled={cargando}>
            Generar atención
          </button>
        </div>
      )}

      {atencionGenerada && (
        <div className="triage-ready-bar" style={{ background: '#EAF6EE', borderColor: 'var(--triage-IV)' }}>
          <span>Atención médica generada · ID {atencionGenerada.id_atencion}</span>
        </div>
      )}

      <form className="input-bar" onSubmit={enviarMensaje}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Describa los síntomas del paciente…"
          disabled={cargando}
        />
        <button type="submit" disabled={cargando || !input.trim()}>
          Enviar
        </button>
      </form>
    </div>
  )
}
