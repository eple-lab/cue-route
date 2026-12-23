/**
 * 지난 강의 목록.
 *
 * 하는 일
 * 1. 정리한 강의를 새것부터 보이고, 누르면 그 강의 화면으로 간다.
 * 2. 모두 보이고 칸 안에서 스크롤한다. 6개 이상이면 제목이나 날짜로 찾는다.
 * 3. 정리하는 중인 강의가 있으면 5초마다 다시 읽는다.
 * 4. 유튜브 썸네일은 부르지 않는다(CSP와 개인정보).
 * 5. 공개 데모에서는 녹화한 두 줄을 읽는다.
 *
 * 근거: docs/11-api.md · D-0015
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { useEffect, useState } from 'react'
import { getMeta, getRuns } from '../api/client'
import { demoMeta, demoRuns } from '../api/source'
import type { Meta, RouteConfig, RunSummary } from '../api/types'
import { OUT, REVIEW } from '../state/run'
import { findTab, makeTabs, tint, type Tab } from '../state/view'

const REFRESH_MS = 5000
const SEARCH_FROM = 6
// 서버 설정을 못 읽었을 때 쓰는 이름
const LABELS: Record<string, string> = { TASK: '할 일·일정', QNA: '질의응답', CONCEPT: '개념·이론' }

function when(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const two = (n: number) => String(n).padStart(2, '0')
  return `${d.getMonth() + 1}월 ${d.getDate()}일 ${two(d.getHours())}:${two(d.getMinutes())}`
}

const minutes = (seconds: number) => (seconds < 60 ? '1분 미만' : `${Math.round(seconds / 60)}분`)

/** 같은 영상을 여러 번 정리했으면 오래된 것부터 1, 2, … */
function repeats(runs: RunSummary[]): Record<string, number> {
  const seen: Record<string, number> = {}
  const order: Record<string, number> = {}
  for (const r of [...runs].reverse()) order[r.run_id] = seen[r.video_id] = (seen[r.video_id] ?? 0) + 1
  return Object.fromEntries(runs.filter((r) => r.video_id && seen[r.video_id] > 1).map((r) => [r.run_id, order[r.run_id]]))
}

function fallbackRoutes(runs: RunSummary[]): RouteConfig[] {
  const names = new Set(runs.flatMap((r) => Object.keys(r.counts ?? {})))
  names.delete(REVIEW)
  names.delete(OUT)
  return [...names].map((name) => ({ name, label: LABELS[name] ?? name, description: '', handler: '', tools: [], guard_joke: false }))
}

function Row({ run, nth, tabs, demo }: { run: RunSummary; nth?: number; tabs: Tab[]; demo: boolean }) {
  const counts = run.counts ?? {}
  const known = tabs.map((t) => t.key).filter((k) => counts[k] > 0)
  const others = Object.keys(counts).filter((k) => counts[k] > 0 && !known.includes(k))
  return (
    <li>
      <a className="run" href={`#/lectures/${encodeURIComponent(run.run_id)}`}>
        <b>{run.title}</b>{nth && <small>같은 영상 {nth}번째</small>}
        <span className="meta">
          <span className="num">{when(run.started_at)}</span>
          <span className="num">{minutes(run.length)}</span>
          {[...known, ...others].map((key) => {
            const tab = findTab(tabs, key)
            return (
              <span key={key} className="num" title={tab.label}>
                <i className="dot" style={tint(tab.color)} /><span className="sr">{tab.label} </span>{counts[key]}
              </span>
            )
          })}
          {demo && !run.route_only && <span className="flag">정리한 결과</span>}
          {run.status === 'running' && <span className="flag">정리하는 중</span>}
          {run.status === 'failed' && <span className="flag bad">끝내지 못함</span>}
          {run.route_only && <span className="flag">라우팅만 확인</span>}
        </span>
      </a>
    </li>
  )
}

export function RunList({ demo = false }: { demo?: boolean }) {
  const [data, setData] = useState<{ runs: RunSummary[]; tabs: Tab[] } | 'error' | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [query, setQuery] = useState('')

  useEffect(() => {
    let stopped = false
    let timer: number | undefined
    let running = false
    let meta: Promise<Pick<Meta, 'routes'> | null> | undefined
    const read = async () => {
      try {
        meta ??= (demo ? demoMeta() : getMeta()).catch(() => null)
        const [{ runs }, config] = await Promise.all([demo ? demoRuns() : getRuns(), meta])
        if (!Array.isArray(runs)) throw new Error('shape')
        if (stopped) return
        running = runs.some((r) => r.status === 'running')
        setData({ runs, tabs: makeTabs(config?.routes ?? fallbackRoutes(runs)) })
      } catch {
        if (stopped) return
        // 다시 읽기에 실패하면 보던 목록을 두고 다음에 또 읽는다
        if (!running) setData('error')
      }
      if (running) timer = window.setTimeout(read, REFRESH_MS)
    }
    void read()
    return () => {
      stopped = true
      window.clearTimeout(timer)
    }
  }, [attempt, demo])

  const runs = data && data !== 'error' ? data.runs : []
  const nth = repeats(runs)
  const word = query.trim().toLowerCase()
  const found = runs.filter((r) => !word || `${r.title} ${when(r.started_at)}`.toLowerCase().includes(word))

  let body
  if (data === null) body = <p className="empty">불러오는 중이에요…</p>
  else if (data === 'error') {
    body = (
      <div className="empty">
        <p className="err" role="alert">지난 강의를 불러오지 못했어요</p>
        <button type="button" className="btn" onClick={() => { setData(null); setAttempt((n) => n + 1) }}>다시 시도</button>
      </div>
    )
  } else if (!runs.length) body = <p className="empty">아직 정리한 강의가 없어요. 오른쪽에서 첫 강의를 등록해 보세요</p>
  else if (!found.length) body = <p className="empty">찾는 강의가 없어요</p>
  else body = <ul>{found.map((r) => <Row key={r.run_id} run={r} nth={nth[r.run_id]} tabs={data.tabs} demo={demo} />)}</ul>

  return (
    <section className="past" aria-labelledby="past-title">
      <h2 id="past-title">지난 강의 바로보기</h2>
      {runs.length >= SEARCH_FROM && (
        <input type="search" value={query} onChange={(e) => setQuery(e.target.value)}
          aria-label="지난 강의 찾기" placeholder="제목이나 날짜로 찾기" />
      )}
      {body}
    </section>
  )
}
