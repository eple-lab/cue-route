/**
 * 사건 목록을 화면 상태로 바꾸는 순수 함수.
 *
 * 하는 일
 * 1. 받은 사건을 차례로 반영한다. 같은 group_id의 result는 나중 것이 이긴다. 모르는 사건은 버린다.
 * 2. 사람이 고른 범주를 사람이 고른 result가 올 때까지 기억한다.
 * 3. 저장된 확신도로 넘기기를 다시 계산한다(라우팅만 확인).
 *
 * 근거: docs/11-api.md 3절 · docs/03-routing.md 3절 · D-0017
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import type { Cue, Decision, EventPage, Outcome, Result, RouteConfig, RunEvent, Segment } from '../api/types'

export const OUT = 'OUT_OF_SCOPE'
export const REVIEW = 'REVIEW'

export type Started = Extract<RunEvent, { type: 'run_started' }>

export interface RunState {
  next: number
  done: boolean
  started: Started | null
  decisions: Record<string, Decision>
  outcomes: Record<string, Outcome>
  results: Record<string, Result>
  /** group_id → 사람이 고른 범주. 사람이 고른 result를 기다리는 중 */
  picking: Record<string, string>
  finished: boolean
  failed: string | null
}

export type RunAction =
  | { type: 'page'; after: number; page: EventPage }
  | { type: 'pick'; groupId: string; route: string }
  | { type: 'pickFailed'; groupId: string }

export const initialRun: RunState = {
  next: 0, done: false, started: null, decisions: {}, outcomes: {}, results: {},
  picking: {}, finished: false, failed: null,
}

function without(map: Record<string, string>, key: string): Record<string, string> {
  const rest = { ...map }
  delete rest[key]
  return rest
}

function apply(state: RunState, event: RunEvent): RunState {
  switch (event?.type) {
    case 'run_started':
      return { ...state, started: event }
    case 'decision':
      return { ...state, decisions: { ...state.decisions, [event.decision.segment_id]: event.decision } }
    case 'outcome':
      return { ...state, outcomes: { ...state.outcomes, [event.outcome.segment_id]: event.outcome } }
    case 'result': {
      const id = event.result.group_id
      const picking = event.result.picked_by_human ? without(state.picking, id) : state.picking
      return { ...state, results: { ...state.results, [id]: event.result }, picking }
    }
    case 'run_finished':
      return { ...state, finished: true }
    case 'run_failed':
      return { ...state, failed: event.message }
    default:
      return state
  }
}

export function runReducer(state: RunState, action: RunAction): RunState {
  if (action.type === 'pick') return { ...state, picking: { ...state.picking, [action.groupId]: action.route } }
  if (action.type === 'pickFailed') return { ...state, picking: without(state.picking, action.groupId) }
  // 이미 반영한 쪽이 다시 오면 버린다
  if (action.after !== state.next || !Array.isArray(action.page?.events)) return state
  const next = action.page.events.reduce(apply, state)
  return { ...next, next: action.page.next, done: action.page.done }
}

/** 시작 시각 순서의 결과 */
export const resultList = (state: RunState): Result[] =>
  Object.values(state.results).sort((a, b) => a.start - b.start)

/** 조각 번호 → 지금 들어 있는 곳(범주, REVIEW, OUT_OF_SCOPE). 아직 모르면 null */
export function segmentRoutes(state: RunState): Record<string, string | null> {
  const map: Record<string, string | null> = {}
  const place = (action: string, route: string | null) => (action === 'HANDLE' ? route : action)
  for (const o of Object.values(state.outcomes)) map[o.segment_id] = place(o.action, o.route)
  for (const r of Object.values(state.results))
    for (const id of r.segment_ids) map[id] = state.picking[r.group_id] ?? place(r.action, r.route)
  return map
}

/** 조각 번호 → 그 조각의 대본 줄. 줄 수(lines)만큼 차례로 나눈다 */
export function segmentCues(cues: Cue[], segments: Segment[]): Record<string, Cue[]> {
  const map: Record<string, Cue[]> = {}
  let at = 0
  for (const s of segments) {
    map[s.id] = cues.slice(at, at + s.lines)
    at += s.lines
  }
  return map
}

export const segmentAt = (segments: Segment[], t: number): Segment | undefined =>
  segments.findLast((s) => s.start <= t)

export interface Thresholds { threshold: number; unclear_threshold: number; joke_threshold: number }

/** 저장된 분류 값으로 보낼 곳을 다시 정한다. 서버를 부르지 않는다. */
export function gate(d: Decision, routes: RouteConfig[], t: Thresholds): string {
  const config = routes.find((r) => r.name === d.route)
  if (d.error || d.route === null || (!config && d.route !== OUT)) return REVIEW
  if (d.refused || d.confidence < t.threshold || d.unclear >= t.unclear_threshold) return REVIEW
  if (config?.guard_joke && d.joke >= t.joke_threshold) return REVIEW
  return d.route
}
