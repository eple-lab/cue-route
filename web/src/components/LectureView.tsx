/**
 * 강의 화면.
 *
 * 하는 일
 * 1. 사건을 받아 영상, 띠, 대본, 정리 카드를 그린다.
 * 2. 검토 대기 고르기와 라우팅만 확인 화면을 다룬다.
 * 3. 누른 시각이나 바꾼 탭에 맞는 카드로 목록을 옮긴다.
 * 4. 영상 번호가 비어 있으면 유튜브 대신 가짜 시계를 쓴다.
 *
 * 근거: docs/mockups/lecture-v1.html · D-0017
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 * 2026-12-24  eple-lab (Claude)  좁은 화면에서 검토하기를 누르면 탭 줄로 옮김 (탭이 화면 아래에 있어 단추만 사라져 보였음)
 */
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties } from 'react'
import type { Source } from '../api/source'
import { useClock } from '../player/useClock'
import { useYouTube } from '../player/useYouTube'
import { gate, resultList, REVIEW, segmentAt, segmentCues, segmentRoutes, type RunState, type Started } from '../state/run'
import { findTab, makeTabs, tint } from '../state/view'
import { useSplit, WIDTH } from '../state/useSplit'
import { useRun } from '../state/useRun'
import { ResultCard, type CardContext } from './Cards'
import { ClockPlayer } from './ClockPlayer'
import { Header, type Theme } from './Header'
import { LeftPane } from './LeftPane'
import { Player } from './Player'
import { ResultTabs } from './ResultTabs'
import { ReviewCard } from './ReviewCard'
import { RouteOnlyTable } from './RouteOnlyTable'
import { RouteStrip } from './RouteStrip'
import { Splitter } from './Splitter'
import { Transcript } from './Transcript'
import { useCardScroll } from './useCardScroll'

interface Props { source: Source; runId: string; theme: Theme; onNew: () => void; pollMs?: number }

export function LectureView({ source, runId, theme, onNew, pollMs }: Props) {
  const { state, loadError, expired, pick } = useRun(source, runId, pollMs)
  const name = state.started?.lecture.title ?? '강의'
  useEffect(() => { document.title = `${name} · cue-route` }, [name])
  const fresh = (
    <button type="button" className="btn" onClick={onNew}>강의 목록</button>
  )

  if (!state.started) {
    return (
      <>
        <Header title="강의" note={source.demo ? '공개 데모' : undefined} theme={theme}>{fresh}</Header>
        <main className="start">
          {state.failed || loadError
            ? <p className="empty err" role="alert">{state.failed ?? loadError}</p>
            : <p className="empty">불러오는 중이에요…</p>}
        </main>
      </>
    )
  }
  return (
    <Lecture state={state} started={state.started} loadError={loadError} expired={expired} pick={pick}
      demo={source.demo} theme={theme} fresh={fresh} />
  )
}

interface LectureProps {
  state: RunState
  started: Started
  loadError: string | null
  expired: string | null
  pick: (groupId: string, route: string) => Promise<string | null>
  demo: boolean
  theme: Theme
  fresh: React.ReactNode
}

function Lecture({ state, started, loadError, expired, pick, demo, theme, fresh }: LectureProps) {
  const { lecture, segments } = started
  const tabs = useMemo(() => makeTabs(started.routes), [started.routes])
  const cues = useMemo(() => segmentCues(started.cues, segments), [started.cues, segments])
  const [selected, setSelected] = useState(tabs[0].key)
  const [pickError, setPickError] = useState<string | null>(null)
  const [threshold, setThreshold] = useState(started.threshold)
  const [t, setT] = useState(0)
  const [width, setLeft] = useSplit(WIDTH)
  const left = width ?? WIDTH.fallback
  const area = useRef<HTMLElement>(null)
  const routeOnly = started.route_only
  const results = resultList(state)
  const current = segmentAt(segments, t)
  const length = (started.cues.at(-1)?.t ?? 0) + 10

  const regated: Record<string, string> = {}
  if (routeOnly) {
    for (const d of Object.values(state.decisions))
      regated[d.segment_id] = gate(d, started.routes, { ...started, threshold })
  }
  const places = routeOnly ? regated : segmentRoutes(state)

  // 결과를 탭별로 나눈다. 고른 범주를 기다리는 묶음은 그 탭에 둔다.
  const tabOf = (r: (typeof results)[number]) =>
    state.picking[r.group_id] ?? (r.action === 'HANDLE' ? r.route ?? REVIEW : r.action)
  const counts: Record<string, number> = {}
  for (const r of results) {
    const items = r.output?.kind === 'checklist' ? r.output.items.length
      : r.output?.kind === 'qa_pairs' ? r.output.pairs.length : 1
    counts[tabOf(r)] = (counts[tabOf(r)] ?? 0) + (state.picking[r.group_id] ? 1 : items)
  }
  const shown = results.filter((r) => tabOf(r) === selected)
  const ends = new Map(segments.map((s) => [s.id, s.end ?? Infinity]))
  const { list, scrollCards } = useCardScroll(shown.map((r) => ({ start: r.start, end: ends.get(r.segment_ids.at(-1)!) ?? Infinity })))

  // 사용자가 시각을 옮긴 적이 있는지
  const moved = useRef(false)
  const follow = useCallback((to: number) => {
    moved.current = true
    scrollCards({ t: to, tab: false })
  }, [scrollCards])
  const onTime = useCallback((now: number, jumped: boolean) => {
    setT(now)
    if (jumped) follow(now)
  }, [follow])
  const youtube = useYouTube(lecture.video_id, onTime)
  const fake = useClock(length, onTime)
  const player = lecture.video_id ? youtube : fake
  const seekPlayer = player.seek
  const seek = useCallback((to: number) => {
    setT(to)
    seekPlayer(to)
    follow(to)
  }, [seekPlayer, follow])
  // 시각을 옮긴 적이 없을 때 탭마다 보던 자리
  const seen = useRef<Record<string, number>>({})
  const selectTab = (key: string) => {
    if (key === selected) return
    seen.current[selected] = list.current?.scrollTop ?? 0
    setSelected(key)
    const still = !moved.current && t < 1
    scrollCards({ t: still ? null : t, tab: true, top: still ? seen.current[key] : undefined })
  }
  // 좁은 화면에서는 탭이 아래에 있다. 탭이 그려진 뒤, 카드로 옮기는 useCardScroll 다음에 옮긴다
  const right = useRef<HTMLElement>(null)
  const [reviewAsked, setReviewAsked] = useState(0)
  useLayoutEffect(() => {
    if (!reviewAsked || !window.matchMedia?.('(max-width: 980px)').matches) return
    right.current?.querySelector('[role=tab][aria-selected=true]')?.scrollIntoView?.({ block: 'start', inline: 'nearest', behavior: 'instant' })
  }, [reviewAsked])
  const openReview = () => {
    selectTab(REVIEW)
    setReviewAsked((n) => n + 1)
  }
  const reviews = counts[REVIEW] ?? 0
  const ctx: CardContext = { runId: started.run_id, tabs, cues, decisions: state.decisions, seek }
  const running = !state.finished && !state.failed

  const choose = async (groupId: string, route: string) => {
    setPickError(null)
    if (reviews <= 1) setSelected(route) // 검토할 것이 남아 있으면 이 탭에 머문다
    const error = await pick(groupId, route)
    if (error) {
      setPickError(error)
      setSelected(REVIEW)
    }
  }

  // 다시 시도는 같은 범주라서 탭을 옮기지 않는다
  const retry = async (groupId: string, route: string) => {
    setPickError(null)
    setPickError(await pick(groupId, route))
  }

  let status: React.ReactNode
  if (state.failed) status = '정리를 끝내지 못했어요'
  else if (running) {
    const decided = Object.keys(state.outcomes).length
    const covered = results.reduce((n, r) => n + r.segment_ids.length, 0)
    const classifying = decided < segments.length
    status = (
      <>
        <progress max={segments.length || 1} value={classifying ? decided : covered} aria-label="정리한 조각" />
        {classifying ? ` 분류하는 중 ${decided}/${segments.length}` : ` 정리하는 중 · 묶음 ${results.length}개`}
      </>
    )
  } else if (routeOnly) status = '분류 끝'
  else status = reviews ? `정리 끝 · 검토할 조각 ${reviews}개` : '정리 끝'

  const reviewCount = Object.values(regated).filter((p) => p === REVIEW).length

  return (
    <>
      <Header title={lecture.title} note={demo ? '공개 데모' : undefined} state={status} theme={theme}>
        {!routeOnly && !running && reviews > 0 && selected !== REVIEW && (
          <button type="button" className="btn main" onClick={openReview}>검토하기 →</button>
        )}
        {fresh}
      </Header>
      {routeOnly && (
        <div className="band">
          <b>라우팅만 확인하는 중</b>
          <span className="opt">정리하는 AI는 부르지 않아요</span>
          <label>확신도 기준{' '}
            <input type="range" min={0} max={1} step={0.05} value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))} />{' '}
            <b className="num">{threshold.toFixed(2)}</b>
          </label>
          <span className="num">검토 대기 {reviewCount} / {Object.keys(regated).length}</span>
        </div>
      )}
      {(state.failed || pickError || expired || loadError) && (
        <div className="alert" role="alert">
          {pickError ?? expired ?? state.failed ?? loadError}
          {state.failed && fresh}
        </div>
      )}
      <main className="lecture" ref={area} style={{ '--l': `${left}fr`, '--r': `${100 - left}fr` } as CSSProperties}>
        <LeftPane
          video={
            <>
              {lecture.video_id
                ? <Player videoId={lecture.video_id} holder={youtube.holder} problem={youtube.problem} />
                : <ClockPlayer time={fake.time} length={length} playing={fake.playing} toggle={fake.toggle} />}
              <RouteStrip segments={segments} places={places} tabs={tabs} length={length} t={t} current={current?.id} seek={seek} />
            </>
          }
          script={<Transcript segments={segments} cues={cues} places={places} tabs={tabs} t={t} seek={seek} />}
        />
        <Splitter axis="x" label="영상과 정리의 폭" range={WIDTH} value={left} onChange={setLeft}
          measure={() => {
            const total = (area.current?.getBoundingClientRect().width ?? 0) - 14
            return { total, size: (total * left) / 100, min: (total * WIDTH.min) / 100, max: (total * WIDTH.max) / 100 }
          }} />
        <section className="right" ref={right} aria-label="정리한 내용">
          {!routeOnly && (
            <ResultTabs tabs={tabs} selected={selected} counts={counts} select={selectTab}
              now={current ? places[current.id] ?? null : null} />
          )}
          {routeOnly ? (
            <div className="cards"><RouteOnlyTable segments={segments} places={regated} ctx={ctx} /></div>
          ) : (
            <div className="cards" id="cards" ref={list} role="tabpanel" aria-labelledby={`tab-${selected}`}>
              {shown.map((r) => {
                const now = !!current && r.segment_ids.includes(current.id)
                if (state.picking[r.group_id]) {
                  return (
                    <article key={r.group_id} className="card wait" style={tint(findTab(tabs, selected).color)}>
                      고른 범주로 정리하는 중이에요…
                    </article>
                  )
                }
                if (r.action === 'REVIEW') {
                  return (
                    <ReviewCard key={r.group_id} result={r} now={now} ctx={ctx}
                      reason={r.segment_ids.map((id) => state.outcomes[id]?.handoff).find(Boolean)}
                      pick={(route) => void choose(r.group_id, route)} />
                  )
                }
                const route = !demo && r.status === 'failed' && r.action === 'HANDLE' ? r.route : null
                return (
                  <ResultCard key={r.group_id} result={r} now={now} ctx={ctx}
                    retry={route ? () => void retry(r.group_id, route) : undefined} />
                )
              })}
              {!shown.length && !running && <p className="empty">{findTab(tabs, selected).empty}</p>}
              {running && <div className="card wait">다음 조각을 정리하고 있어요…</div>}
            </div>
          )}
        </section>
      </main>
    </>
  )
}
