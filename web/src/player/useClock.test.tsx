// 영상이 없는 강의의 가짜 시계. 근거: D-0014
import { act, cleanup, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useClock } from './useClock'

beforeEach(() => { vi.useFakeTimers() })
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.restoreAllMocks()
})

const start = () => {
  const onTime = vi.fn()
  const view = renderHook(() => useClock(10, onTime))
  const wait = (ms: number) => act(() => { vi.advanceTimersByTime(ms) })
  const toggle = () => act(() => view.result.current.toggle())
  return { ...view, onTime, wait, toggle }
}

describe('useClock', () => {
  it('재생하면 1초에 1초씩, 멈추면 선다', () => {
    const { result, onTime, wait, toggle } = start()
    wait(1000)
    expect(onTime).not.toHaveBeenCalled()
    toggle()
    wait(2000)
    expect(result.current.time).toBe(2)
    expect(onTime).toHaveBeenLastCalledWith(2, false)
    toggle()
    wait(2000)
    expect([result.current.time, result.current.playing]).toEqual([2, false])
  })

  it('누른 자리로 가고, 끝에서 멈추고, 다시 누르면 처음부터', () => {
    const { result, wait, toggle } = start()
    act(() => result.current.seek(9))
    toggle()
    wait(3000)
    expect([result.current.time, result.current.playing]).toEqual([10, false])
    toggle()
    wait(500)
    expect(result.current.time).toBe(0.5)
    act(() => result.current.seek(-5))
    expect(result.current.time).toBe(0)
    act(() => result.current.seek(999))
    expect(result.current.time).toBe(10)
  })

  it('탭이 숨으면 가지 않고, 화면을 떠나면 멈춘다', () => {
    const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(true)
    const { result, onTime, wait, toggle, unmount } = start()
    toggle()
    wait(2000)
    expect(result.current.time).toBe(0)
    hidden.mockReturnValue(false)
    wait(500)
    expect(result.current.time).toBe(0.5)
    unmount()
    onTime.mockClear()
    vi.advanceTimersByTime(5000)
    expect(onTime).not.toHaveBeenCalled()
  })
})
