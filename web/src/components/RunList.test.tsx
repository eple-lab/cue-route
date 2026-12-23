// 지난 강의 목록. 근거: D-0010
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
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
    expect(await screen.findByRole('heading', { name: '지난 강의' })).toBeTruthy()
    const [first, second, third] = links()
    expect(first.getAttribute('href')).toBe('#/lectures/r3')
    for (const text of ['강의 3', '같은 영상 2번째', '12월 23일 19:26', '79분', '정리하는 중', '개념·이론 4', '검토 대기 2'])
      expect(first.textContent).toContain(text)
    expect(first.textContent).not.toContain('할 일')
    expect(second.textContent).toMatch(/<b>&.*끝내지 못함.*라우팅만 확인/)
    expect(third.textContent).toContain('같은 영상 1번째')
    expect(screen.queryByRole('searchbox')).toBeNull()
    expect(screen.queryByRole('button', { name: /더 보기/ })).toBeNull()
  })

  it('처음 5개, 더 보기, 제목이나 날짜로 찾기', async () => {
    serve(() => reply({ runs: Array.from({ length: 8 }, (_, i) => run(i, i === 7 ? { started_at: '2026-01-02T08:05:00' } : {})) }))
    render(<App />)
    await screen.findByRole('searchbox')
    expect(links()).toHaveLength(5)
    fireEvent.click(screen.getByRole('button', { name: '＋ 3개 더 보기' }))
    expect(links()).toHaveLength(8)
    const find = (value: string) => fireEvent.change(screen.getByRole('searchbox'), { target: { value } })
    find('강의 6')
    expect(links()).toHaveLength(1)
    find('1월 2일')
    expect(links()[0].textContent).toContain('강의 7')
    find('없는 말')
    expect(links()).toHaveLength(0)
    expect(screen.getByText('찾는 강의가 없어요')).toBeTruthy()
  })

  it('비면 아무것도 보이지 않는다', async () => {
    const mock = serve(() => reply({ runs: [] }))
    render(<App />)
    await vi.waitFor(() => expect(mock).toHaveBeenCalledWith('/api/runs', undefined))
    await new Promise((r) => setTimeout(r, 10))
    expect(screen.queryByText('지난 강의')).toBeNull()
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
    window.history.replaceState(null, '', '/?demo')
    render(<App />)
    await screen.findByRole('button', { name: '강의 목록' })
    expect(mock).not.toHaveBeenCalled()
  })
})
