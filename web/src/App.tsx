/**
 * 화면의 뿌리.
 *
 * 하는 일
 * 1. 주소의 해시로 첫 화면(#/, 강의 목록: 지난 강의와 새 강의 등록)과 강의 화면(#/lectures/<run_id>)을 고른다.
 * 2. 밝은/어두운 테마를 기억한다.
 * 3. 데모 빌드(npm run build:demo)나 ?demo면 서버 없이 녹화한 결과를 보인다.
 *
 * 근거: D-0010 · D-0014
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { demoSource, serverSource } from './api/source'
import { DemoIntro } from './components/DemoIntro'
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

/** 첫 화면: 왼쪽은 지난 강의, 오른쪽은 새 강의 등록. 좁으면 위아래 */
function Home({ theme, demo }: { theme: Theme; demo: boolean }) {
  const register = useRef<HTMLElement>(null)
  useEffect(() => { document.title = '강의 목록 · cue-route' }, [])
  return (
    <>
      <Header title="강의 목록" theme={theme}>
        {!demo && <button type="button" className="btn jump" onClick={() => register.current?.scrollIntoView?.({ block: 'start' })}>새 강의 등록 ↓</button>}
      </Header>
      <main className="home">
        <RunList demo={demo} />
        {demo ? <DemoIntro /> : (
          <section className="register" ref={register} aria-labelledby="register-title">
            <h2 id="register-title">새 강의 등록</h2>
            <StartForm onStarted={(id) => { window.location.hash = `#/lectures/${id}` }} />
          </section>
        )}
      </main>
    </>
  )
}

export default function App() {
  const theme = useTheme()
  const hash = useSyncExternalStore(subscribe, () => window.location.hash)
  const demo = import.meta.env.MODE === 'demo' || new URLSearchParams(window.location.search).has('demo')
  const runId = runIdFrom(hash)

  if (runId) {
    return (
      <LectureView key={runId} runId={runId} source={demo ? demoSource : serverSource} theme={theme}
        onNew={() => { window.location.hash = '#/' }} />
    )
  }
  return <Home theme={theme} demo={demo} />
}
