// 데모 자료 출처. 문장에 기대지 않고 모양만 본다. 근거: D-0014
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createDemoSource, demoMeta, demoRuns } from './source'
import type { Result, RunEvent } from './types'
import file from '../demo/demo.json'

const groups = Object.keys(file.picks)
const [group] = groups
const [route] = Object.keys((file.picks as Record<string, object>)[group])
const added = (events: RunEvent[]) => events.slice(file.events.length).map((e) => (e as { result: Result }).result)

afterEach(() => vi.useRealTimers())

describe('데모 자료', () => {
  it('목록은 두 줄이고 범주 설정도 파일에서 읽는다', async () => {
    const { runs } = await demoRuns()
    expect(runs.map((r) => r.run_id)).toEqual(['demo', 'demo-routes'])
    expect(runs.map((r) => r.route_only)).toEqual([false, true])
    expect((await demoMeta()).routes.length).toBeGreaterThan(0)
  })

  it('사건은 after부터 주고, 없는 강의는 not_found', async () => {
    const source = createDemoSource()
    const all = await source.events('demo', 0)
    expect(all).toMatchObject({ done: true, next: file.events.length })
    expect((await source.events('demo', 2)).events).toHaveLength(file.events.length - 2)
    await expect(source.events('nope', 0)).rejects.toMatchObject({ code: 'not_found' })
    await expect(source.events('__proto__', 0)).rejects.toMatchObject({ code: 'not_found' })
  })

  it('고르면 0.8초 뒤에 미리 만든 결과가 붙는다', async () => {
    const source = createDemoSource()
    await source.events('demo', 0)
    vi.useFakeTimers()
    await source.pick('demo', group, route)
    await vi.advanceTimersByTimeAsync(700)
    expect(added((await source.events('demo', 0)).events)).toEqual([])
    await vi.advanceTimersByTimeAsync(200)
    expect(added((await source.events('demo', 0)).events)).toMatchObject([{ group_id: group, route, picked_by_human: true }])
    // 새로 열면 처음으로
    expect(added((await createDemoSource().events('demo', 0)).events)).toEqual([])
  })

  it('범위 밖은 만들어 넣는다', async () => {
    const source = createDemoSource(0)
    await source.pick('demo', group, 'OUT_OF_SCOPE')
    await new Promise((r) => setTimeout(r, 5))
    expect(added((await source.events('demo', 0)).events)).toMatchObject(
      [{ group_id: group, action: 'OUT_OF_SCOPE', status: 'skipped', output: null, route: null, picked_by_human: true }])
  })

  it('미리 만든 것이 없으면 실패한다', async () => {
    const source = createDemoSource()
    await expect(source.pick('demo', group, 'NOPE')).rejects.toThrow()
    await expect(source.pick('demo', 'g999', route)).rejects.toThrow()
    await expect(source.pick('demo', 'g999', 'OUT_OF_SCOPE')).rejects.toThrow()
    await expect(source.pick('demo', 'constructor', 'name')).rejects.toThrow()
  })
})
