// 누른 시각의 카드로 스크롤. 근거: docs/mockups/README.md
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Source } from '../api/source'
import type { RunEvent } from '../api/types'
import { LectureView } from './LectureView'

const player = vi.hoisted(() => ({ onTime: (_t: number, _jumped: boolean) => {} }))
vi.mock('../player/useYouTube', () => ({
  isVideoId: () => true,
  useYouTube: (_id: string, onTime: (t: number, jumped: boolean) => void) => {
    player.onTime = onTime
    return { holder: { current: null }, seek: () => {}, problem: null }
  },
}))

const route = (name: string) => ({ name, label: name, description: '', handler: 'x', tools: [], guard_joke: false })
const starts = [0, 100, 200, 300]
const events: RunEvent[] = [
  {
    type: 'run_started', run_id: 'r1',
    lecture: { id: 'r1', course_id: 'd', order: 1, title: '시험 강의', video_id: 'abcdefghijk', uploaded_on: null },
    cues: starts.map((t, i) => ({ t, text: `줄 ${i}` })),
    segments: starts.map((t, i) => ({ id: `s${i}`, start: t, end: starts[i + 1] ?? null, text: `줄 ${i}`, lines: 1 })),
    routes: [route('QNA'), route('CONCEPT')],
    config_version: '1', manual_version: '1', router: 'rule', route_only: false,
    threshold: 0.5, unclear_threshold: 0.5, joke_threshold: 0.5,
  },
  ...starts.map((start, i): RunEvent => ({ type: 'result', result: {
    group_id: `g${i}`, segment_ids: [`s${i}`], start, route: i % 2 ? 'QNA' : 'CONCEPT', action: 'HANDLE', status: 'failed',
    output: null, warnings: [], tool_calls: [], model: null, picked_by_human: false,
  } })),
  { type: 'run_finished', seconds: 1, counts: {} },
]
const source: Source = { frozen: false, pick: async () => ({}), events: async (_id, after) => ({ events: events.slice(after), next: events.length, done: true }) }

let scrolls: ScrollToOptions[] = []
let pageScrolls = 0
let narrow = false
beforeEach(() => {
  scrolls = []
  pageScrolls = 0
  narrow = false
  Element.prototype.scrollTo = function (this: Element, o?: unknown) {
    if (this.classList.contains('cards')) scrolls.push(o as ScrollToOptions)
  }
  Element.prototype.scrollIntoView = function () { pageScrolls += 1 }
  vi.spyOn(HTMLElement.prototype, 'offsetTop', 'get').mockImplementation(function (this: HTMLElement) {
    return this.tagName === 'ARTICLE' ? Array.from(this.parentElement!.children).indexOf(this) * 100 : 0
  })
  vi.stubGlobal('matchMedia', (q: string) => ({ matches: narrow && q.includes('980'), addEventListener: () => {}, removeEventListener: () => {} }))
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  delete (Element.prototype as Partial<Element>).scrollTo
  delete (Element.prototype as Partial<Element>).scrollIntoView
})

async function show() {
  const view = render(<LectureView source={source} runId="r1" onNew={() => {}} theme={{ theme: 'dark', toggle: () => {} }} />)
  await screen.findByText('시험 강의')
  const flashed = () => Array.from(view.container.querySelectorAll('[data-flash] .quote')).map((e) => e.textContent)
  return { ...view, flashed }
}
const tab = (name: RegExp) => fireEvent.click(screen.getByRole('tab', { name }))
const cue = (i: number) => fireEvent.click(screen.getByRole('button', { name: new RegExp(`줄 ${i}$`) }))

describe('카드 스크롤', () => {
  it('대본 줄을 누르면 그 카드로, 탭을 바꾸면 가까운 카드로 간다. 탭은 저절로 안 바뀐다', async () => {
    const { flashed } = await show()
    cue(2)
    expect(scrolls.at(-1)).toMatchObject({ top: 100, behavior: 'smooth' })
    expect(flashed()).toEqual(['줄 2'])
    expect(screen.getByRole('tab', { name: /개념 노트/ }).getAttribute('aria-selected')).toBe('true')
    tab(/질문과 답/)
    expect(scrolls.at(-1)).toMatchObject({ top: 0, behavior: 'instant' })
    expect(flashed()).toEqual(['줄 1'])
    expect(pageScrolls).toBe(0)
  })

  it('1.5초 뒤 표시를 지운다', async () => {
    const { flashed } = await show()
    vi.useFakeTimers()
    cue(2)
    act(() => { vi.advanceTimersByTime(1400) })
    expect(flashed()).toEqual(['줄 2'])
    act(() => { vi.advanceTimersByTime(200) })
    expect(flashed()).toEqual([])
  })

  it('저절로 흐를 때는 두고, 재생 막대로 옮기면 간다', async () => {
    await show()
    act(() => player.onTime(200, false))
    expect(scrolls).toEqual([])
    act(() => player.onTime(250, true))
    expect(scrolls).toHaveLength(1)
    expect(scrolls[0]).toMatchObject({ top: 100 })
  })

  it('처음 그대로면 탭을 바꿔도 맨 위', async () => {
    const { flashed } = await show()
    tab(/질문과 답/)
    expect(scrolls.at(-1)).toMatchObject({ top: 0 })
    expect(flashed()).toEqual([])
  })

  it('움직임 줄이기면 바로 간다', async () => {
    vi.stubGlobal('matchMedia', (q: string) => ({ matches: q.includes('reduced'), addEventListener: () => {}, removeEventListener: () => {} }))
    await show()
    cue(2)
    expect(scrolls.at(-1)).toMatchObject({ behavior: 'instant' })
  })

  it('좁은 화면에서는 탭을 바꿨을 때만 옮긴다', async () => {
    narrow = true
    await show()
    cue(2)
    act(() => player.onTime(300, true))
    expect([scrolls.length, pageScrolls]).toEqual([0, 0])
    tab(/질문과 답/)
    expect([scrolls.length, pageScrolls]).toEqual([0, 1])
  })

  it('탭을 바꾸면 곧바로, 그려지기 전에 그 카드에 있다', async () => {
    await show()
    act(() => player.onTime(200, false))
    cue(2)
    tab(/질문과 답/)
    tab(/개념 노트/)
    expect(scrolls.at(-1)).toMatchObject({ top: 100, behavior: 'instant' })
    cue(0)
    expect(scrolls.at(-1)).toMatchObject({ top: 0, behavior: 'smooth' })
    expect(document.title).toBe('시험 강의 · cue-route')
  })

  it('시각을 옮긴 적이 없으면 탭마다 보던 자리를 기억한다', async () => {
    const { container } = await show()
    const list = container.querySelector('.cards')!
    list.scrollTop = 70
    tab(/질문과 답/)
    expect(scrolls.at(-1)).toMatchObject({ top: 0 })
    list.scrollTop = 30
    tab(/개념 노트/)
    expect(scrolls.at(-1)).toMatchObject({ top: 70, behavior: 'instant' })
    tab(/질문과 답/)
    expect(scrolls.at(-1)).toMatchObject({ top: 30 })
  })
})
