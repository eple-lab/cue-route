/**
 * 화면의 뿌리.
 *
 * 하는 일
 * 1. 주소의 해시로 첫 화면(#/, 새 강의와 지난 강의)과 강의 화면(#/lectures/<run_id>)을 고른다.
 * 2. 밝은/어두운 테마를 기억한다.
 * 3. ?demo면 서버 없이 미리 만든 결과를 보인다.
 *
 * 근거: D-0010 · D-0014
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { useEffect, useState, useSyncExternalStore } from 'react'
import { demoSource, serverSource } from './api/source'
import { Header, type Theme } from './components/Header'
import { LectureView } from './components/LectureView'
import { RunList } from './components/RunList'
import { StartForm } from './components/StartForm'
import { load, save } from './state/storage'

const subscribe = (change: () => void) => {
  window.addEventListener('hashchange', change)
  return () => window.removeEventListener('hashchange', change)
}

const runIdFrom = (hash: string) => /^#\/lectures\/([\w-]+)$/.exec(hash)?.[1] ?? null

function useTheme(): Theme {
  const [theme, setTheme] = useState<Theme['theme']>(() => (load('cue-route-theme') === 'light' ? 'light' : 'dark'))
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    save('cue-route-theme', theme)
  }, [theme])
  return { theme, toggle: () => setTheme((v) => (v === 'dark' ? 'light' : 'dark')) }
}

export default function App() {
  const theme = useTheme()
  const hash = useSyncExternalStore(subscribe, () => window.location.hash)
  const demo = new URLSearchParams(window.location.search).has('demo')
  const runId = demo ? 'demo' : runIdFrom(hash)

  if (runId) {
    return (
      <LectureView key={runId} runId={runId} source={demo ? demoSource : serverSource} theme={theme}
        onNew={() => { window.location.hash = '#/' }} />
    )
  }
  return (
    <>
      <Header title="새 강의" theme={theme} />
      <StartForm onStarted={(id) => { window.location.hash = `#/lectures/${id}` }}>
        <RunList />
      </StartForm>
    </>
  )
}
