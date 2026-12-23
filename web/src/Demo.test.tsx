// 공개 데모. 서버도 유튜브도 부르지 않는다. 문장에 기대지 않는다. 근거: D-0014
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import file from './demo/demo.json'
import type { Source } from './api/source'
import { LectureView } from './components/LectureView'

const fetchMock = vi.fn()
beforeEach(() => {
  vi.stubEnv('MODE', 'demo')
  vi.stubGlobal('fetch', fetchMock)
})
afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
  vi.useRealTimers()
  window.history.replaceState(null, '', '/')
  // 밖의 것을 하나도 부르지 않았다
  expect(fetchMock).not.toHaveBeenCalled()
  expect(document.querySelector('script[src]')).toBeNull()
})

const routes = (file.events[0] as { routes: { name: string; label: string }[] }).routes
const labels = routes.map((r) => r.label)
const tabName = ({ TASK: '할 일', QNA: '질문과 답', CONCEPT: '개념 노트' } as Record<string, string>)[routes[0].name]
const open = async (id = 'demo') => {
  window.location.hash = `#/lectures/${id}`
  const view = render(<App />)
  await screen.findByText(file.summary.title)
  return view
}

describe('첫 화면', () => {
  it('두 줄 목록과 소개. 등록 폼은 없다', async () => {
    render(<App />)
    expect(await screen.findByText('정리한 결과')).toBeTruthy()
    const rows = screen.getAllByRole('link').filter((a) => a.classList.contains('run'))
    expect(rows.map((a) => a.getAttribute('href'))).toEqual(['#/lectures/demo', '#/lectures/demo-routes'])
    expect(rows[1].textContent).toContain('라우팅만 확인')
    expect(screen.getByRole('heading', { name: 'cue-route' })).toBeTruthy()
    expect(screen.queryByRole('button', { name: /정리 시작|새 강의 등록/ })).toBeNull()
    expect(screen.getByRole('link', { name: '정리한 강의 열기' }).getAttribute('href')).toBe('#/lectures/demo')
    expect(screen.getByRole('link', { name: '라우팅만 확인 열기' }).getAttribute('href')).toBe('#/lectures/demo-routes')
    for (const [name, href] of [['코드', 'https://github.com/eple-lab/cue-route'], ['보고서', 'https://github.com/eple-lab/cue-route/blob/main/REPORT.md']]) {
      const link = screen.getByRole('link', { name })
      expect([link.getAttribute('href'), link.getAttribute('target'), link.getAttribute('rel')]).toEqual([href, '_blank', 'noopener noreferrer'])
    }
  })
})

describe('강의 화면', () => {
  it('꼬리표와 가짜 시계. 재생하면 대본이 따라온다', async () => {
    const { container } = await open()
    expect(screen.getByText('공개 데모')).toBeTruthy()
    expect((screen.getByRole('button', { name: '강의 목록' }) as HTMLButtonElement).disabled).toBe(false)
    expect(screen.getByText('공개 데모에는 영상을 넣지 않았어요')).toBeTruthy()
    const line = () => container.querySelector('.cue[aria-current="true"]')?.textContent
    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: '재생' }))
    act(() => { vi.advanceTimersByTime(20000) })
    expect(container.querySelector('.player')!.textContent).toContain('0:20 /')
    expect(line()).toContain('0:')
    fireEvent.click(screen.getByRole('button', { name: '멈춤' }))
    const cues = container.querySelectorAll<HTMLButtonElement>('.cue')
    fireEvent.click(cues[cues.length - 1])
    expect(line()).toBe(cues[cues.length - 1].textContent)
  })

  it('검토 대기를 고르면 정리하는 중을 거쳐 바뀐다', async () => {
    await open()
    fireEvent.click(screen.getByRole('tab', { name: /검토 대기/ }))
    const groups = () => screen.queryAllByRole('group', { name: '보낼 곳 고르기' })
    const before = groups().length
    expect(before).toBeGreaterThan(1)
    const realTimeout = window.setTimeout.bind(window)
    vi.useFakeTimers()
    const wait = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms) })
    // 결과 파일은 진짜 시간으로 불러온다. 정해진 시간만 기다리면 바쁜 PC에서 떨어지므로 바뀔 때까지 기다린다
    const until = async (ready: () => boolean) => {
      for (let i = 0; i < 200 && !ready(); i++) {
        await wait(100)
        await new Promise((r) => realTimeout(r, 5))
      }
      expect(ready()).toBe(true)
    }
    fireEvent.click(screen.getAllByRole('button', { name: labels[0] })[0])
    await wait(100)
    // 검토할 것이 남아 있어 이 탭에 머물고, 고른 묶음은 그 범주 탭에서 정리 중이다
    expect(groups()).toHaveLength(before - 1)
    fireEvent.click(screen.getByRole('tab', { name: new RegExp(tabName) }))
    expect(screen.getByText('고른 범주로 정리하는 중이에요…')).toBeTruthy()
    await until(() => !screen.queryByText('고른 범주로 정리하는 중이에요…'))
    fireEvent.click(screen.getByRole('tab', { name: /검토 대기/ }))
    expect(groups()).toHaveLength(before - 1)
    fireEvent.click(screen.getAllByRole('button', { name: '범위 밖' })[0])
    await until(() => groups().length === before - 2)
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('없는 강의는 알린다', async () => {
    window.location.hash = '#/lectures/nope'
    render(<App />)
    expect((await screen.findByRole('alert')).textContent).toBeTruthy()
  })

  it('데모에서는 다시 시도를 숨긴다', async () => {
    const events = file.events.map((e) => (e.type === 'result' ? { ...e, result: { ...e.result, status: 'failed', action: 'HANDLE', route: 'CONCEPT' } } : e))
    const source = { demo: true, pick: async () => ({}), events: async () => ({ events, next: events.length, done: true }) } as unknown as Source
    render(<LectureView source={source} runId="demo" onNew={() => {}} theme={{ theme: 'dark', toggle: () => {} }} />)
    await screen.findAllByText('이 부분은 정리하지 못했어요')
    expect(screen.queryByRole('button', { name: '다시 시도' })).toBeNull()
  })
})
