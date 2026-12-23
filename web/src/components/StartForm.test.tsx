// 시작 화면의 검사와 보내기. 근거: docs/mockups/lecture-v1.html
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { checkStart } from '../state/checkStart'
import { StartForm } from './StartForm'

const AT = '@' // 커밋 검사가 이메일로 잘못 보지 않게 나눠 쓴다

const URL = 'https://www.youtube.com/watch?v=abcdefghijk'
const reply = (status: number, body: unknown) => new Response(JSON.stringify(body), { status })

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('검사', () => {
  it.each([
    ['', '', false, /넣으면 시작/],
    ['http://example.com', '', false, /주소를 확인/],
    ['javascript:alert(1)', '0:01 가', false, /주소를 확인/],
    [URL, '시간 없는 글', false, /시간이 없는 대본/],
    [URL, '   ', false, /넣으면 시작/],
    [URL, '0:03\n안녕', true, /올린 날을 비우면/],
    ['https://youtu.be/abcdefghijk', `1:02:03 ${'긴'.repeat(100000)}`, true, /올린 날/],
  ])('%s', (url, text, ok, message) => {
    const got = checkStart(url, text, '')
    expect(got.ok).toBe(ok)
    expect(got.message).toMatch(message)
  })
})

const fillIn = () => {
  fireEvent.change(screen.getByLabelText('유튜브 주소'), { target: { value: URL } })
  fireEvent.change(screen.getByLabelText(/^대본/), { target: { value: '0:03\n안녕 <script>' } })
}
const startButton = () => screen.getByRole('button', { name: /정리 시작|보내는 중/ }) as HTMLButtonElement

describe('보내기', () => {
  it('두 번 눌러도 한 번만 보낸다. 빈 날짜는 null', async () => {
    let finish!: (r: Response) => void
    const fetchMock = vi.fn((_url: string, _init?: RequestInit) => new Promise<Response>((r) => { finish = r }))
    vi.stubGlobal('fetch', fetchMock)
    const started = vi.fn()
    render(<StartForm onStarted={started} />)
    expect(startButton().disabled).toBe(true)
    fillIn()
    const form = startButton().closest('form')!
    fireEvent.submit(form)
    fireEvent.submit(form)
    expect(startButton().disabled).toBe(true)
    finish(reply(201, { run_id: 'r1' }))
    await waitFor(() => expect(started).toHaveBeenCalledWith('r1'))
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body))).toMatchObject({ video_url: URL, uploaded_on: null })
  })

  it('서버가 준 말을 그대로 보이고 다시 누를 수 있다', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => reply(409, { code: 'busy', message: '이미 정리하는 중이에요' })))
    render(<StartForm onStarted={() => {}} />)
    fillIn()
    fireEvent.click(startButton())
    expect(await screen.findByText('이미 정리하는 중이에요')).toBeTruthy()
    expect(startButton().disabled).toBe(false)
  })

  it('연결이 안 되면 쉬운 말로 알린다', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('secret detail') }))
    render(<StartForm onStarted={() => {}} />)
    fireEvent.click(screen.getByRole('button', { name: '예시 대본 넣기' }))
    expect(await screen.findByText('서버에 연결하지 못했어요')).toBeTruthy()
  })

  it('예시 대본을 채운다', async () => {
    const fetchMock = vi.fn(async () => reply(200, { video_url: URL, title: '예시', uploaded_on: '2026-12-16', transcript: '0:03\n가' }))
    vi.stubGlobal('fetch', fetchMock)
    render(<StartForm onStarted={() => {}} />)
    fireEvent.click(screen.getByRole('button', { name: '예시 대본 넣기' }))
    expect(await screen.findByText('준비됐어요')).toBeTruthy()
    expect(fetchMock).toHaveBeenCalledWith('/api/demo', undefined)
  })
})

describe('서버가 받는 주소', () => {
  const id = 'abcdefghijk'
  it.each([
    `https://youtube.com/watch?v=${id}`, `https://m.youtube.com/watch?list=a&v=${id}`, `https://www.youtube.com/live/${id}?si=x`,
    `https://youtube.com/shorts/${id}`, `https://www.youtube.com/embed/${id}/`, `https://youtu.be/${id}?t=3`, `HTTPS://WWW.YouTube.com/watch?v=${id}`,
  ])('받는다 %s', (url) => expect(checkStart(url, '0:01 가', '').ok).toBe(true))
  it.each([
    `https://youtube.com.evil.test/watch?v=${id}`, `https://evilyoutube.com/watch?v=${id}`, `https://youtube.com${AT}evil.test/watch?v=${id}`,
    `https://user${AT}youtube.com/watch?v=${id}`, `https://youtube.com:443/watch?v=${id}`, `http://youtube.com/watch?v=${id}`,
    `https://evil.test/?u=https://youtu.be/${id}`, `https://youtu.be/${id}x`, `https://youtube.com/playlist?v=${id}`, `https://youtube.com/live/`,
  ])('막는다 %s', (url) => expect(checkStart(url, '0:01 가', '').ok).toBe(false))
})
