// 카드 상태, 검토 고르기, 탭, 라우팅만 확인, 영상 실패. 근거: docs/mockups/lecture-v1.html
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiFailure } from '../api/client'
import { createDemoSource, type Source } from '../api/source'
import type { Result, RunEvent } from '../api/types'
import { LectureView } from './LectureView'

vi.mock('../player/useYouTube', () => ({
  isVideoId: (id: string) => /^[\w-]{11}$/.test(id),
  useYouTube: (id: string) => ({
    holder: { current: null },
    seek: () => {},
    problem: id.length === 11 ? null : { title: '이 영상은 여기서 재생할 수 없어요', detail: '' },
  }),
}))

afterEach(cleanup)

const route = (name: string, label: string) => ({ name, label, description: '', handler: 'x', tools: [], guard_joke: false })

const started = (over: object = {}): RunEvent => ({
  type: 'run_started', run_id: 'r1',
  lecture: { id: 'r1', course_id: 'default', order: 1, title: '시험 강의', video_id: 'abcdefghijk', uploaded_on: '2026-12-16' },
  cues: [{ t: 0, text: '<img src=x> 첫 줄' }, { t: 10, text: '둘째 줄' }],
  segments: [{ id: 's001', start: 0, end: 10, text: '첫 줄', lines: 1 }, { id: 's002', start: 10, end: null, text: '둘째 줄', lines: 1 }],
  routes: [route('TASK', '할 일·일정'), route('QNA', '질의응답'), route('CONCEPT', '개념·이론')],
  config_version: '1', manual_version: '1', router: 'rule', route_only: false,
  threshold: 0.5, unclear_threshold: 0.5, joke_threshold: 0.5, ...over,
})
const result = (over: Partial<Result>): RunEvent => ({
  type: 'result',
  result: {
    group_id: 'g001', segment_ids: ['s001'], start: 0, route: 'CONCEPT', action: 'HANDLE', status: 'done',
    output: null, warnings: [], tool_calls: [], model: null, picked_by_human: false, ...over,
  },
})
const finished: RunEvent = { type: 'run_finished', seconds: 1, counts: {} }
const review: RunEvent[] = [
  started(),
  { type: 'outcome', outcome: { segment_id: 's002', action: 'REVIEW', route: null, handoff: 'joke_task', rechecked: true } },
  result({ group_id: 'g002', segment_ids: ['s002'], start: 10, route: null, action: 'REVIEW', status: 'skipped' }),
  finished,
]

function fake(events: RunEvent[], pick: Source['pick'] = async () => ({})) {
  const log = [...events]
  const source: Source = {
    demo: false,
    events: async (_id, after) => ({ events: log.slice(after), next: log.length, done: true }),
    pick,
  }
  return { log, source }
}
const show = (source: Source) =>
  render(<LectureView source={source} runId={source.demo ? 'demo' : 'r1'} pollMs={5} onNew={() => {}} theme={{ theme: 'dark', toggle: () => {} }} />)
const tab = (name: RegExp) => screen.getByRole('tab', { name })

describe('카드', () => {
  it('할 일의 상태별 꼬리표와 계산한 날짜, 주의를 보인다', async () => {
    const item = (task: string, status: string, due_text = '', due_date: string | null = null) => ({ task, status, due_text, due_date })
    show(fake([started(), result({
      route: 'TASK', warnings: ['원문에 없는 숫자가 있어요: 30'],
      output: { kind: 'checklist', items: [
        item('올리기', 'past', '이번 주 금요일까지', '2026-12-18'),
        item('해 보기', 'no_deadline'),
        item('확인', 'needs_check', '조만간'),
      ] as never },
    }), finished]).source)
    await screen.findByText('시험 강의')
    fireEvent.click(tab(/할 일/))
    expect(screen.getByText('“이번 주 금요일까지” → 2026년 12월 18일 금요일 (영상 올린 날 기준)')).toBeTruthy()
    for (const text of ['지난 일정', '해 보기 · 기한 없음', '날짜 확인 필요', '주의: 원문에 없는 숫자가 있어요: 30'])
      expect(screen.getByText(text)).toBeTruthy()
    expect(screen.getAllByRole('checkbox')).toHaveLength(3)
  })

  it('답 없음, 실패, 개념 노트. 원문은 글자로만 들어간다', async () => {
    const { container } = show(fake([
      started(),
      result({ output: { kind: 'concept_note', title: '제목', body: '**데이터 분할**\n설명 ** 그대로 <b>글</b>', formulas: ['a = b'], analogy: '냉장고', exam_emphasis: true } }),
      result({ group_id: 'g002', segment_ids: ['s002'], route: 'QNA', output: { kind: 'qa_pairs', pairs: [{ question: '왜?', answer: null }] } }),
      result({ group_id: 'g003', status: 'failed' }),
      finished,
    ]).source)
    await screen.findByText('제목')
    for (const text of ['a = b', '비유: 냉장고', '시험 강조', '이 부분은 정리하지 못했어요'])
      expect(screen.getByText(text)).toBeTruthy()
    expect(container.querySelector('img')).toBeNull()
    expect(container.querySelector('p.body strong')?.textContent).toBe('데이터 분할')
    expect(container.querySelector('p.body b')).toBeNull()
    expect(container.querySelector('p.body')?.textContent).toContain('설명 ** 그대로 <b>글</b>')
    fireEvent.click(tab(/질문과 답/))
    expect(screen.getByText('대본에 답이 없어요')).toBeTruthy()
  })

  it('정리하는 중에는 진행과 끝난 카드를 보이고, 실패하면 말과 강의 목록 단추를 보인다', async () => {
    const { log, source } = fake([started(), result({ status: 'failed' })])
    source.events = async (_id, after) => ({ events: log.slice(after), next: log.length, done: false })
    show(source)
    expect(await screen.findByText(/분류하는 중 0\/2/)).toBeTruthy()
    expect(screen.getByText('다음 조각을 정리하고 있어요…')).toBeTruthy()
    log.push({ type: 'run_failed', message: '모델에 연결하지 못했어요' })
    expect((await screen.findByRole('alert')).textContent).toContain('모델에 연결하지 못했어요')
    expect(screen.getAllByRole('button', { name: '강의 목록' }).length).toBeGreaterThan(0)
  })

  it('범주가 하나 늘어도 탭과 고르기 단추가 나온다', async () => {
    const events = [...review]
    events[0] = started({ routes: [route('TASK', '할 일·일정'), route('NEWS', '새 소식')] })
    show(fake(events).source)
    await screen.findByText('시험 강의')
    expect(tab(/새 소식/)).toBeTruthy()
    fireEvent.click(tab(/검토 대기/))
    expect(screen.getByRole('button', { name: '새 소식' })).toBeTruthy()
  })
})

describe('검토 고르기', () => {
  it('정리하는 중을 보이고 새 결과가 오면 바뀐다', async () => {
    const pick = vi.fn(async () => ({}))
    const { log, source } = fake(review, pick)
    show(source)
    await screen.findByText('시험 강의')
    fireEvent.click(screen.getByRole('button', { name: '검토하기 →' }))
    expect(screen.getByText('농담 말투에 할 일이 섞여 있어요')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: '질의응답' }))
    expect(screen.getByText('고른 범주로 정리하는 중이에요…')).toBeTruthy()
    expect(tab(/질문과 답/).getAttribute('aria-selected')).toBe('true')
    expect(pick).toHaveBeenCalledWith('r1', 'g002', 'QNA')
    log.push(result({ group_id: 'g002', segment_ids: ['s002'], route: 'QNA', picked_by_human: true,
      output: { kind: 'qa_pairs', pairs: [{ question: '새 질문', answer: '새 답' }] } }))
    expect(await screen.findByText('새 답')).toBeTruthy()
    expect(screen.queryByText('고른 범주로 정리하는 중이에요…')).toBeNull()
    expect(pick).toHaveBeenCalledTimes(1)
  })

  it.each([[true, ['검토 대기']], [false, []]])('검토하기를 누르면 좁은 화면(%s)에서만 그 탭 줄로 간다', async (narrow, expected) => {
    const went: string[] = []
    vi.stubGlobal('matchMedia', (q: string) => ({ matches: narrow && q.includes('980'), addEventListener: () => {}, removeEventListener: () => {} }))
    Element.prototype.scrollIntoView = function (this: Element, o?: unknown) {
      // 단추가 사라져 높이가 바뀐 뒤에 옮겨야 자리가 맞는다
      expect(screen.queryByRole('button', { name: '검토하기 →' })).toBeNull()
      if ((o as ScrollIntoViewOptions).block === 'start') went.push(this.textContent!.replace(/\d+$/, ''))
    }
    try {
      show(fake(review).source)
      await screen.findByText('시험 강의')
      fireEvent.click(screen.getByRole('button', { name: '검토하기 →' }))
      expect(tab(/검토 대기/).getAttribute('aria-selected')).toBe('true')
      expect(went).toEqual(expected)
    } finally {
      delete (Element.prototype as Partial<Element>).scrollIntoView
    }
  })

  it('실패하면 되돌리고 알린다', async () => {
    show(fake(review, async () => { throw new ApiFailure('busy', '이미 정리하는 중이에요') }).source)
    await screen.findByText('시험 강의')
    fireEvent.click(tab(/검토 대기/))
    fireEvent.click(screen.getByRole('button', { name: '할 일·일정' }))
    expect((await screen.findByRole('alert')).textContent).toContain('이미 정리하는 중이에요')
    await waitFor(() => expect(tab(/검토 대기/).getAttribute('aria-selected')).toBe('true'))
    expect(screen.getByText('농담 말투에 할 일이 섞여 있어요')).toBeTruthy()
  })
})

describe('그 밖의 화면', () => {
  it('라우팅만 확인: 기준을 옮기면 저장된 값으로 다시 계산한다', async () => {
    const { source } = fake([
      started({ route_only: true }),
      { type: 'decision', decision: { segment_id: 's001', route: 'QNA', confidence: 0.6, joke: 0, unclear: 0, refused: false, flagged: false,
        reason: '', rule: null, router: 'rule', model: null, error: null } },
      finished,
    ])
    show(source)
    expect(await screen.findByText('검토 대기 0 / 1')).toBeTruthy()
    fireEvent.change(screen.getByRole('slider'), { target: { value: '0.8' } })
    expect(screen.getByText('검토 대기 1 / 1')).toBeTruthy()
    expect(screen.queryByRole('tab')).toBeNull()
  })

  it('영상을 재생할 수 없어도 대본은 보인다. 주소가 이상하면 링크는 없다', async () => {
    const lecture = { id: 'r1', course_id: 'd', order: 1, title: '시험 강의', video_id: '"><x', uploaded_on: null }
    show(fake([started({ lecture }), finished]).source)
    expect(await screen.findByText('이 영상은 여기서 재생할 수 없어요')).toBeTruthy()
    expect(screen.queryByRole('link')).toBeNull()
    expect(screen.getByText('둘째 줄')).toBeTruthy()
  })

  it('데모: 파일로 그리고, 고를 수 있고 꼬리표를 붙인다', async () => {
    show(createDemoSource())
    fireEvent.click(await screen.findByRole('tab', { name: /검토 대기/ }))
    expect(screen.getByText('공개 데모')).toBeTruthy()
    for (const b of screen.getAllByRole('button', { name: '질의응답' })) expect((b as HTMLButtonElement).disabled).toBe(false)
  })

  it('없는 실행이면 서버의 말을 보인다', async () => {
    const source: Source = { demo: false, pick: async () => ({}), events: async () => { throw new ApiFailure('not_found', '없는 실행이에요') } }
    show(source)
    expect((await screen.findByRole('alert')).textContent).toBe('없는 실행이에요')
  })
})

const human = (over: Partial<Result>) => result({ group_id: 'g002', segment_ids: ['s002'], start: 10, route: 'QNA', picked_by_human: true, ...over })
const answered = { kind: 'qa_pairs' as const, pairs: [{ question: '새 질문', answer: '새 답' }] }
const WAIT = '고른 범주로 정리하는 중이에요…'

describe('독립 검토에서 나온 것', () => {
  it('정리 중에 고른 묶음은 run_failed 뒤에 온 결과도 받는다', async () => {
    const log = review.slice(0, 3)
    let done = false
    const source: Source = { demo: false, pick: async () => ({}), events: async (_id, after) => ({ events: log.slice(after), next: log.length, done }) }
    show(source)
    await screen.findByText('시험 강의')
    fireEvent.click(tab(/검토 대기/))
    fireEvent.click(screen.getByRole('button', { name: '질의응답' }))
    log.push({ type: 'run_failed', message: '멈췄어요' }, result({ group_id: 'g002', segment_ids: ['s002'], route: 'QNA', status: 'failed' }))
    expect(await screen.findByText(WAIT)).toBeTruthy()
    await screen.findByRole('alert')
    expect(screen.getByText(WAIT)).toBeTruthy()
    log.push(human({ output: answered }))
    done = true
    expect(await screen.findByText('새 답')).toBeTruthy()
  })

  it('끝난 뒤 60초가 지나도 결과가 없으면 고르기를 되돌린다', async () => {
    vi.useFakeTimers()
    try {
      const { source } = fake(review)
      show(source)
      const wait = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms) })
      await wait(20)
      fireEvent.click(tab(/검토 대기/))
      fireEvent.click(screen.getByRole('button', { name: '질의응답' }))
      await wait(59000)
      expect(screen.getByText(WAIT)).toBeTruthy()
      await wait(2000)
      expect(screen.queryByText(WAIT)).toBeNull()
      expect(screen.getByRole('alert').textContent).toBe('시간이 너무 걸려요. 다시 골라 주세요')
      fireEvent.click(tab(/검토 대기/))
      expect(screen.getByText('농담 말투에 할 일이 섞여 있어요')).toBeTruthy()
    } finally {
      vi.useRealTimers()
    }
  })

  it.each([true, false])('실패한 카드(사람이 고름: %s)는 같은 범주로 다시 보낸다', async (picked) => {
    const pick = vi.fn(async () => ({}))
    const { log, source } = fake([started(), human({ status: 'failed', picked_by_human: picked }), finished], pick)
    show(source)
    await screen.findByText('시험 강의')
    fireEvent.click(tab(/질문과 답/))
    fireEvent.click(screen.getByRole('button', { name: '다시 시도' }))
    expect(screen.getByText(WAIT)).toBeTruthy()
    expect(pick).toHaveBeenCalledWith('r1', 'g002', 'QNA')
    log.push(human({ output: answered }))
    expect(await screen.findByText('새 답')).toBeTruthy()
  })

  it('다시 시도가 거절되면 그 탭에 머물고 알린다', async () => {
    const { source } = fake([started(), human({ status: 'failed' }), finished], async () => { throw new ApiFailure('busy', '이미 정리하는 중이에요') })
    show(source)
    await screen.findByText('시험 강의')
    fireEvent.click(tab(/질문과 답/))
    fireEvent.click(screen.getByRole('button', { name: '다시 시도' }))
    expect((await screen.findByRole('alert')).textContent).toBe('이미 정리하는 중이에요')
    expect(tab(/질문과 답/).getAttribute('aria-selected')).toBe('true')
    expect(screen.getByRole('button', { name: '다시 시도' })).toBeTruthy()
  })

  it.each([false, true])('할 일 체크는 탭을 바꿔도 남는다 (저장 막힘: %s)', async (blocked) => {
    if (blocked) {
      vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('blocked') })
      vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('blocked') })
    }
    const item = { task: '올리기', status: 'no_deadline' as const, due_text: '', due_date: null }
    const id = blocked ? 'g008' : 'g007'
    show(fake([started(), result({ group_id: id, route: 'TASK', output: { kind: 'checklist', items: [item] } }), finished]).source)
    await screen.findByText('시험 강의')
    fireEvent.click(tab(/할 일/))
    const box = () => screen.getByRole('checkbox') as HTMLInputElement
    expect(box().checked).toBe(false)
    fireEvent.click(box())
    fireEvent.click(tab(/개념 노트/))
    fireEvent.click(tab(/할 일/))
    expect(box().checked).toBe(true)
    vi.restoreAllMocks()
  })

  const flagged = (segment_id: string): RunEvent => ({ type: 'decision', decision: {
    segment_id, route: 'CONCEPT', confidence: 0.9, joke: 0, unclear: 0, refused: false, flagged: true,
    reason: '', rule: null, router: 'rule', model: null, error: null } })
  const NOTICE = 'AI에게 시키는 말이 들어 있어요. 따르지 않았어요'

  it('시키는 말이 든 카드에 알린다', async () => {
    show(fake([...review.slice(0, 3), flagged('s002'), result({}), finished]).source)
    await screen.findByText('시험 강의')
    expect(screen.queryByText(NOTICE)).toBeNull()
    fireEvent.click(tab(/검토 대기/))
    expect(screen.getByText(NOTICE).className).toBe('warn')
  })

  it('라우팅만 확인 표에도 표시한다', async () => {
    show(fake([started({ route_only: true }), flagged('s001'), finished]).source)
    expect(await screen.findByText(NOTICE)).toBeTruthy()
  })
})
