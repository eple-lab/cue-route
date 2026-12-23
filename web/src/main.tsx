/**
 * 앱 시작.
 *
 * 하는 일: App을 화면에 붙인다.
 * 근거: D-0010
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
