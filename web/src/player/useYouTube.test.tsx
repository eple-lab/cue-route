// 플레이어가 알려 주는 시각과 뛴 것. 근거: docs/mockups/README.md
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useYouTube } from './useYouTube'

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  delete window.YT
})

async function start(onTime: (t: number, jumped: boolean) => void) {
  vi.useFakeTimers()
  const fake = { time: 0 }
  let ready = () => {}
  window.YT = { Player: class {
    constructor(_el: HTMLElement, options: object) { ready = (options as { events: { onReady: () => void } }).events.onReady }
    getCurrentTime() { return fake.time }
    seekTo() {}
    destroy() {}
  } }
  let seek = (_t: number) => {}
  function Probe() {
    const p = useYouTube('abcdefghijk', onTime)
    seek = p.seek
    return <div ref={p.holder} />
  }
  render(<Probe />)
  await act(async () => {})
  act(() => ready())
  const tick = (time: number) => act(() => { fake.time = time; vi.advanceTimersByTime(250) })
  return { tick, seek: (t: number) => act(() => seek(t)) }
}

describe('useYouTube', () => {
  it('처음 값은 뛴 것이 아니고, 그 뒤 크게 옮기면 뛴 것이다', async () => {
    const onTime = vi.fn()
    const { tick } = await start(onTime)
    await tick(600)
    await tick(600.25)
    await tick(900)
    await tick(30)
    expect(onTime.mock.calls).toEqual([[600, false], [600.25, false], [900, true], [30, true]])
  })

  it('처음이 0초면 알리지 않고, 막대로 옮긴 것은 뛴 것이다', async () => {
    const onTime = vi.fn()
    const { tick } = await start(onTime)
    await tick(0)
    expect(onTime).not.toHaveBeenCalled()
    await tick(300)
    expect(onTime).toHaveBeenLastCalledWith(300, true)
  })

  it('화면에서 누른 자리로 간 것은 다시 뛴 것으로 치지 않는다', async () => {
    const onTime = vi.fn()
    const { tick, seek } = await start(onTime)
    await tick(5)
    await seek(500)
    await tick(500)
    expect(onTime).toHaveBeenLastCalledWith(500, false)
  })
})
