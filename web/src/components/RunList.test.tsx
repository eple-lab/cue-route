// 지난 강의 목록. 근거: D-0010
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import type { RunSummary } from '../api/types'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  window.history.replaceState(null, '', '/')
})

const run = (i: number, over: Partial<RunSummary> = {}): RunSummary => ({
  run_id: `r${i}`, title: `강의 ${i}`, video_id: `v${i}`, uploaded_on: null, started_at: '2026-12-23T19:26:00',
  status: 'done', route_only: false, router: 'rule', length: 79 * 60 + 5, segments: 3, counts: {}, seconds: 1, ...over,
})
const reply = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

function serve(runs: () => Response) {
  const mock = vi.fn(async (url: string, _init?: RequestInit) => (url === '/api/runs' ? runs() : reply({ code: 'x', message: 'x' }, 404)))
  vi.stubGlobal('fetch', mock)
  return mock
}
const links = () => screen.queryAllByRole('link')

describe('지난 강의', () => {
  it('제목, 날짜, 길이, 건수, 상태, 같은 영상 번호를 보이고 주소로 이어진다', async () => {
    serve(() => reply({ runs: [
      run(3, { video_id: 'same', status: 'running', counts: { CONCEPT: 4, REVIEW: 2, TASK: 0 } }),
      run(2, { status: 'failed', route_only: true, title: '<b>&' }),
      run(1, { video_id: 'same' }),
    ] }))
    render(<App />)
    expect(await screen.findByRole('heading', { name: '지난 강의 바로보기' })).toBeTruthy()
    // 제목은 목록보다 먼저 나온다. 목록까지 기다리지 않으면 느린 PC에서 떨어진다
    const [first, second, third] = await screen.findAllByRole('link')
    expect(first.getAttribute('href')).toBe('#/lectures/r3')
    for (const text of ['강의 3', '같은 영상 2번째', '12월 23일 19:26', '79분', '정리하는 중', '개념·이론 4', '검토 대기 2'])
      expect(first.textContent).toContain(text)
    expect(first.textContent).not.toContain('할 일')
    expect(second.textContent).toMatch(/<b>&.*끝내지 못함.*라우팅만 확인/)
    expect(third.textContent).toContain('같은 영상 1번째')
    expect(screen.queryByRole('searchbox')).toBeNull()
    expect(screen.queryByRole('button', { name: /더 보기/ })).toBeNull()
  })

  it('모두 보이고 더 보기는 없다. 제목이나 날짜로 찾는다', async () => {
    serve(() => reply({ runs: Array.from({ length: 8 }, (_, i) => run(i, i === 7 ? { started_at: '2026-01-02T08:05:00' } : {})) }))
    render(<App />)
    await screen.findByRole('searchbox')
    expect(links()).toHaveLength(8)
    expect(screen.queryByRole('button', { name: /더 보기/ })).toBeNull()
    const find = (value: string) => fireEvent.change(screen.getByRole('searchbox'), { target: { value } })
    find('강의 6')
    expect(links()).toHaveLength(1)
    find('1월 2일')
    expect(links()[0].textContent).toContain('강의 7')
    find('없는 말')
    expect(links()).toHaveLength(0)
    expect(screen.getByText('찾는 강의가 없어요')).toBeTruthy()
  })

  it('비면 안내를 보인다', async () => {
    serve(() => reply({ runs: [] }))
    render(<App />)
    expect(await screen.findByText('아직 정리한 강의가 없어요. 오른쪽에서 첫 강의를 등록해 보세요')).toBeTruthy()
  })

  it('정리하는 중이 있으면 5초마다 다시 읽고, 끝나면 멈춘다', async () => {
    vi.useFakeTimers()
    try {
      const answers = [
        () => reply({ runs: [run(1, { status: 'running' })] }),
        () => reply({ code: 'x', message: 'x' }, 500),
        () => reply({ runs: [run(1)] }),
      ]
      let calls = 0
      serve(() => answers[Math.min(calls++, 2)]())
      render(<App />)
      const wait = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms) })
      await wait(10)
      expect(screen.getByText('정리하는 중')).toBeTruthy()
      await wait(4900)
      expect(calls).toBe(1)
      await wait(200)
      expect(calls).toBe(2)
      expect(screen.getByText('정리하는 중')).toBeTruthy() // 한 번 실패해도 목록은 남는다
      await wait(5000)
      expect(calls).toBe(3)
      expect(screen.queryByText('정리하는 중')).toBeNull()
      await wait(20000)
      expect(calls).toBe(3)
    } finally {
      vi.useRealTimers()
    }
  })

  it('화면을 떠나면 다시 읽지 않는다', async () => {
    vi.useFakeTimers()
    try {
      const mock = serve(() => reply({ runs: [run(1, { status: 'running' })] }))
      const view = render(<App />)
      await act(async () => { await vi.advanceTimersByTimeAsync(10) })
      view.unmount()
      const before = mock.mock.calls.length
      await vi.advanceTimersByTimeAsync(20000)
      expect(mock.mock.calls.length).toBe(before)
    } finally {
      vi.useRealTimers()
    }
  })

  it('불러오지 못하면 알리고 다시 시도한다. 폼은 쓸 수 있다', async () => {
    let ok = false
    serve(() => (ok ? reply({ runs: [run(1)] }) : reply({ code: 'server_error', message: '속 사정' }, 500)))
    render(<App />)
    expect(await screen.findByText('지난 강의를 불러오지 못했어요')).toBeTruthy()
    expect(screen.getByRole('button', { name: '예시 대본 넣기' })).toBeTruthy()
    ok = true
    fireEvent.click(screen.getByRole('button', { name: '다시 시도' }))
    expect(await screen.findByText('강의 1')).toBeTruthy()
  })

  it('모양이 다른 답도 화면을 깨지 않는다', async () => {
    serve(() => reply({}))
    render(<App />)
    expect(await screen.findByText('지난 강의를 불러오지 못했어요')).toBeTruthy()
  })

  it('?demo에서는 부르지 않는다', async () => {
    const mock = serve(() => reply({ runs: [run(1)] }))
    window.history.replaceState(null, '', '/?demo#/lectures/demo')
    render(<App />)
    await screen.findByRole('button', { name: '강의 목록' })
    expect(mock).not.toHaveBeenCalled()
  })
})

describe('첫 화면', () => {
  it('제목은 강의 목록이고 목록과 등록 칸이 있다. 내려가기 단추는 주소를 바꾸지 않는다', async () => {
    serve(() => reply({ runs: [] }))
    const jump = vi.fn()
    Element.prototype.scrollIntoView = jump
    render(<App />)
    expect(document.title).toBe('강의 목록 · cue-route')
    expect(screen.getByRole('banner').textContent).toContain('강의 목록')
    const headings = screen.getAllByRole('heading').map((h) => h.textContent)
    expect(headings).toEqual(['지난 강의 바로보기', '새 강의 등록'])
    expect(screen.getByText('강의 대본을 넣으면 개념, 질문, 할 일로 나눠 정리해요').tagName).toBe('P')
    fireEvent.click(screen.getByRole('button', { name: '새 강의 등록 ↓' }))
    expect(jump).toHaveBeenCalled()
    expect(window.location.hash).toBe('')
    delete (Element.prototype as Partial<Element>).scrollIntoView
  })
})
