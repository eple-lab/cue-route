// 영상과 대본 사이의 가로 손잡이. 근거: docs/mockups/README.md
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { demoSource } from '../api/source'
import { LectureView } from './LectureView'

vi.mock('../player/useYouTube', () => ({
  isVideoId: () => true,
  useYouTube: () => ({ holder: { current: null }, seek: () => {}, problem: null }),
}))

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

const show = async () => {
  vi.spyOn(Element.prototype, 'setPointerCapture').mockImplementation(() => {}) // 흉내 낸 포인터는 잡을 수 없다
  const view = render(<LectureView source={demoSource} runId="demo" onNew={() => {}} theme={{ theme: 'dark', toggle: () => {} }} />)
  const grip = await screen.findByRole('separator', { name: /(영상|대본) 높이/ })
  return { ...view, grip, stack: grip.parentElement! }
}
const now = (el: Element) => el.getAttribute('aria-valuenow')
/** 높이를 흉내 낸다. 전체 614(손잡이 빼고 600), 영상 칸 300, 플레이어 240, 대본 280 */
const fakeSizes = () => vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(function (this: HTMLElement) {
  return this.classList.contains('stack') ? 614 : this.classList.contains('watch') ? 300
    : this.classList.contains('player') ? 240 : this.classList.contains('script') ? 280 : 0
})

describe('가로 손잡이', () => {
  it('처음에는 지금 크기 그대로이고, ↑/↓로 바꾼 값을 기억한다', async () => {
    fakeSizes()
    const { grip, stack, unmount } = await show()
    expect(grip.getAttribute('aria-orientation')).toBe('horizontal')
    expect(stack.classList.contains('sized')).toBe(false)
    fireEvent.keyDown(grip, { key: 'ArrowDown' })
    expect(stack.classList.contains('sized')).toBe(true)
    expect(now(grip)).toBe('52')
    fireEvent.keyDown(grip, { key: 'ArrowUp' })
    expect(now(grip)).toBe('50')
    expect(stack.style.getPropertyValue('--v')).toBe('50fr')
    unmount()
    const again = await show()
    expect(again.stack.style.getPropertyValue('--v')).toBe('50fr')
    fireEvent.doubleClick(again.grip)
    expect(again.stack.classList.contains('sized')).toBe(false)
  })

  it('끌면 영상 160px, 대본 120px 아래로는 줄지 않고, 끄는 동안 표시를 둔다', async () => {
    fakeSizes()
    const { grip, stack } = await show()
    fireEvent.pointerDown(grip, { button: 0, clientY: 300 })
    expect(document.body.classList.contains('resizing')).toBe(true)
    fireEvent.pointerMove(grip, { clientY: 9000 })
    expect(stack.style.getPropertyValue('--v')).toBe('80fr') // (600-120)/600
    fireEvent.pointerMove(grip, { clientY: -9000 })
    expect(stack.style.getPropertyValue('--v')).toBe('36.7fr') // (160+60)/600
    fireEvent.pointerUp(grip)
    expect(document.body.classList.contains('resizing')).toBe(false)
  })

  it('좁은 화면에서는 대본 높이를 화면 높이의 비율로 조절한다', async () => {
    fakeSizes()
    vi.stubGlobal('matchMedia', (q: string) => ({ matches: q.includes('980'), addEventListener: () => {}, removeEventListener: () => {} }))
    vi.stubGlobal('innerHeight', 1000)
    const { grip, stack } = await show()
    expect(screen.queryByRole('separator', { name: /영상 높이/ })).toBeNull()
    fireEvent.pointerDown(grip, { button: 0, clientY: 500 })
    fireEvent.pointerMove(grip, { clientY: 600 })
    expect(stack.style.getPropertyValue('--h')).toBe('38vh')
    fireEvent.pointerMove(grip, { clientY: -9000 })
    expect(stack.style.getPropertyValue('--h')).toBe('15vh')
    fireEvent.pointerUp(grip)
  })
})
