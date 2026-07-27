const COLOR_POR_NIVEL = {
  I: 'var(--triage-I)',
  II: 'var(--triage-II)',
  III: 'var(--triage-III)',
  IV: 'var(--triage-IV)',
}

export default function TriageCard({ resultado }) {
  if (!resultado) return null
  const color = COLOR_POR_NIVEL[resultado.triage] || 'var(--gris-suave)'

  return (
    <div className="triage-card">
      <div className="triage-card-band" style={{ background: color }}>
        <span className="nivel">Triage {resultado.triage}</span>
        <span className="prioridad">{resultado.prioridad}</span>
      </div>
      <div className="triage-card-body">
        <div>
          <div className="campo-label">Especialidad sugerida</div>
          <div>{resultado.especialidadSugerida}</div>
        </div>
        <div>
          <div className="campo-label">Resumen clínico</div>
          <div>{resultado.resumenClinico}</div>
        </div>
        {resultado.justificacionClinica && (
          <div>
            <div className="campo-label">Justificación</div>
            <div>{resultado.justificacionClinica}</div>
          </div>
        )}
        {resultado.protocolosConsultados?.length > 0 && (
          <div>
            <div className="campo-label">Protocolos consultados (RAG)</div>
            <div>{resultado.protocolosConsultados.join(', ')}</div>
          </div>
        )}
      </div>
    </div>
  )
}
