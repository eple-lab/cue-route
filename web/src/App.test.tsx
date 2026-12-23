// 주소에 따른 화면, 테마, 폭 손잡이, 저장이 막힌 브라우저. 근거: docs/mockups/README.md
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  window.history.replaceState(null, '', '/')
})

describe('App', () => {
  it('첫 화면은 새 강의다. 이상한 해시도 첫 화면이다', () => {
    window.location.hash = '#/lectures/../x'
    render(<App />)
    expect(screen.getByRole('button', { name: '정리 시작' })).toBeTruthy()
  })

  it('저장이 막혀도 돌고 테마를 바꾼다', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('blocked') })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('blocked') })
    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: '밝게' }))
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(screen.getByRole('button', { name: '어둡게' })).toBeTruthy()
  })

  it('?demo: 서버 없이 그리고, 폭 손잡이는 28~68 안에서 2씩 움직인다', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch')
    window.history.replaceState(null, '', '/?demo#/lectures/demo')
    render(<App />)
    const grip = await screen.findByRole('separator', { name: '영상과 정리의 폭' })
    const key = (k: string, times = 1) => act(() => { for (let i = 0; i < times; i++) fireEvent.keyDown(grip, { key: k }) })
    const now = () => grip.getAttribute('aria-valuenow')
    await key('Home')
    await key('ArrowRight')
    expect(now()).toBe('47')
    for (let i = 0; i < 20; i++) await key('ArrowRight')
    expect(now()).toBe('68')
    fireEvent.doubleClick(grip)
    expect(now()).toBe('45')
    expect(fetchMock).not.toHaveBeenCalled()
  })
})
