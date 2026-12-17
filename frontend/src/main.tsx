import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { DemoBanner } from './demo/DemoBanner'
import { DEMO } from './demo/flag'
import { installDemo } from './demo/install'

// Demo mode answers backend calls in the browser, so install it before anything fetches
if (DEMO) installDemo()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
    {DEMO && <DemoBanner />}
  </StrictMode>,
)
