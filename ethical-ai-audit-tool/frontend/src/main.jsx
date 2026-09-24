import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'

// Punto de entrada de la SPA (Vite + React). No contiene lógica de negocio:
// su única responsabilidad es montar el árbol de <App /> en el nodo #root
// del index.html generado por Vite.
//
// StrictMode se mantiene activo a propósito: ayuda a detectar en desarrollo
// efectos secundarios no idempotentes (por ejemplo, dobles llamadas a la API
// si algún useEffect de App/ConfigPanel tuviera dependencias mal declaradas),
// ya que React invoca ciertos ciclos de vida dos veces solo en modo dev.
createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
