// reducer, 다시 계산, 탭 만들기. 근거: docs/11-api.md 3절 · docs/03-routing.md 3절
import { describe, expect, it } from 'vitest'
import type { Decision, Result, RouteConfig, RunEvent } from '../api/types'
import { gate, initialRun, resultList, runReducer, segmentCues, segmentRoutes, type RunState } from './run'
import { koreanDate, makeTabs } from './view'

const result = (over: Partial<Result> = {}): Result => ({
  group_id: 'g001', segment_ids: ['s001'], start: 0, route: null, action: 'REVIEW', status: 'skipped',
  output: null, warnings: [], tool_calls: [], model: null, picked_by_human: false, ...over,
})
const feed = (state: RunState, events: unknown[], done = false) =>
  runReducer(state, { type: 'page', after: state.next, page: { events: events as RunEvent[], next: state.next + events.length, done } })

const route = (name: string, guard_joke = false): RouteConfig =>
  ({ name, label: `${name} 이름`, description: '', handler: 'x', tools: [], guard_joke })

describe('reducer', () => {
  it('받은 순서대로 쌓고, 같은 group_id는 나중 것이 이긴다', () => {
    let s = feed(initialRun, [{ type: 'result', result: result() }])
    s = feed(s, [
      { type: 'result', result: result({ group_id: 'g002', start: 9 }) },
      { type: 'result', result: result({ action: 'HANDLE', route: 'QNA', picked_by_human: true }) },
    ], true)
    expect(resultList(s).map((r) => [r.group_id, r.route])).toEqual([['g001', 'QNA'], ['g002', null]])
    expect(s.next).toBe(3)
    expect(s.done).toBe(true)
  })

  it('모르는 사건, 빈 값, 이미 받은 쪽은 무시한다', () => {
    const s = feed(initialRun, [{ type: 'nope' }, null, {}])
    expect(s).toMatchObject({ next: 3, results: {}, started: null })
    const again = runReducer(s, { type: 'page', after: 0, page: { events: [{ type: 'run_finished', seconds: 1, counts: {} }], next: 1, done: true } })
    expect(again).toBe(s)
  })

  it('고른 범주는 새 결과가 오면 지운다. 실패해도 지운다', () => {
    let s = feed(initialRun, [{ type: 'result', result: result() }])
    s = runReducer(s, { type: 'pick', groupId: 'g001', route: 'TASK' })
    expect(segmentRoutes(s).s001).toBe('TASK')
    expect(runReducer(s, { type: 'pickFailed', groupId: 'g001' }).picking).toEqual({})
    s = feed(s, [{ type: 'result', result: result({ action: 'HANDLE', route: 'TASK', picked_by_human: true }) }])
    expect(s.picking).toEqual({})
  })

  it('실패 사건의 말을 남긴다', () => {
    expect(feed(initialRun, [{ type: 'run_failed', message: '멈췄어요' }]).failed).toBe('멈췄어요')
  })

  it('대본 줄은 줄 수만큼 조각에 나눈다', () => {
    const seg = (id: string, lines: number) => ({ id, start: 0, end: null, text: '', lines })
    const cues = [{ t: 1, text: '가' }, { t: 1, text: '나' }, { t: 2, text: '<b>&' }]
    expect(segmentCues(cues, [seg('s001', 2), seg('s002', 5)])).toEqual({ s001: cues.slice(0, 2), s002: cues.slice(2) })
  })
})

describe('넘기기 다시 계산', () => {
  const routes = [route('TASK', true), route('QNA')]
  const t = { threshold: 0.5, unclear_threshold: 0.5, joke_threshold: 0.5 }
  const d = (over: Partial<Decision>): Decision => ({
    segment_id: 's001', route: 'QNA', confidence: 0.9, joke: 0, unclear: 0, refused: false, flagged: false,
    reason: '', rule: null, router: 'rule', model: null, error: null, ...over,
  })

  it.each([
    [{}, 'QNA'],
    [{ confidence: 0.5 }, 'QNA'],
    [{ confidence: 0.49 }, 'REVIEW'],
    [{ unclear: 0.5 }, 'REVIEW'],
    [{ refused: true }, 'REVIEW'],
    [{ error: 'timeout' }, 'REVIEW'],
    [{ route: null }, 'REVIEW'],
    [{ route: 'ETC' }, 'REVIEW'],
    [{ route: 'TASK', joke: 0.9 }, 'REVIEW'],
    [{ route: 'QNA', joke: 0.9 }, 'QNA'],
    [{ route: 'OUT_OF_SCOPE', joke: 1 }, 'OUT_OF_SCOPE'],
  ])('%o → %s', (over, expected) => {
    expect(gate(d(over), routes, t)).toBe(expected)
  })

  it('기준을 올리면 검토 대기가 된다', () => {
    expect(gate(d({ confidence: 0.9 }), routes, { ...t, threshold: 0.95 })).toBe('REVIEW')
  })
})

describe('탭과 날짜', () => {
  it('범주가 늘면 여분 색을 받은 탭이 생긴다', () => {
    const tabs = makeTabs([route('TASK'), route('QNA'), route('CONCEPT'), route('NEWS'), route('CODE')])
    expect(tabs.map((t) => t.key)).toEqual(['CONCEPT', 'QNA', 'TASK', 'NEWS', 'CODE', 'REVIEW', 'OUT_OF_SCOPE'])
    expect(tabs[3]).toMatchObject({ name: 'NEWS 이름', color: '--extra1' })
    expect(tabs[4].color).toBe('--extra2')
  })

  it('요일까지 쓰고, 이상한 값은 그대로 둔다', () => {
    expect(koreanDate('2026-12-18')).toBe('2026년 12월 18일 금요일')
    expect(koreanDate('내일')).toBe('내일')
  })
})
