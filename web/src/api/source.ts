/**
 * 사건을 어디서 읽을지 정하는 곳.
 *
 * 하는 일
 * 1. 서버에서 읽는 것과, 미리 만든 결과 파일에서 읽는 것(?demo)을 같은 모양으로 둔다.
 *
 * 근거: D-0014
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { getEvents, pickRoute } from './client'
import type { EventPage, RunEvent } from './types'

export interface Source {
  /** 미리 만든 결과라서 고르거나 새로 넣을 수 없다 */
  frozen: boolean
  events(runId: string, after: number): Promise<EventPage>
  pick(runId: string, groupId: string, route: string): Promise<unknown>
}

export const serverSource: Source = { frozen: false, events: getEvents, pick: pickRoute }

export const demoSource: Source = {
  frozen: true,
  async events(_runId, after) {
    const file = await import('../fixtures/demo-events.json')
    const all = file.default as unknown as RunEvent[]
    return { events: all.slice(after), next: all.length, done: true }
  },
  pick: () => Promise.reject(new Error('frozen')),
}
