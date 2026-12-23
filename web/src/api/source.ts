/**
 * 사건을 어디서 읽을지 정하는 곳.
 *
 * 하는 일
 * 1. 서버에서 읽는 것과, 녹화한 결과 파일에서 읽는 것(공개 데모, ?demo)을 같은 모양으로 둔다.
 * 2. 데모에서 검토 대기를 고르면 미리 만든 결과를 잠시 뒤에 붙인다. 새로고침하면 처음으로 돌아간다.
 *
 * 근거: D-0014
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 * 2026-12-24  eple-lab (Claude)  공개 데모: 목록 두 줄, 고르기
 */
import { ApiFailure, getEvents, pickRoute } from './client'
import type { EventPage, Result, RouteConfig, RunEvent, RunSummary } from './types'

export interface Source {
  /** 녹화한 결과를 보이는 공개 데모 */
  demo: boolean
  events(runId: string, after: number): Promise<EventPage>
  pick(runId: string, groupId: string, route: string): Promise<unknown>
}

export const serverSource: Source = { demo: false, events: getEvents, pick: pickRoute }

interface Recording { summary: RunSummary; events: RunEvent[]; picks: Record<string, Record<string, Result>> }

// 동적으로 불러와서 데모 자료는 따로 나뉜 파일이 된다
const FILES: Record<string, () => Promise<{ default: unknown }>> = {
  demo: () => import('../demo/demo.json'),
  'demo-routes': () => import('../demo/demo-routes.json'),
}

async function recording(runId: string): Promise<Recording> {
  if (!Object.hasOwn(FILES, runId)) throw new ApiFailure('not_found', '없는 강의예요')
  return (await FILES[runId]()).default as Recording
}

export async function demoRuns(): Promise<{ runs: RunSummary[] }> {
  const all = await Promise.all(Object.keys(FILES).map(recording))
  return { runs: all.map((r) => r.summary) }
}

export async function demoMeta(): Promise<{ routes: RouteConfig[] }> {
  const started = (await recording('demo')).events.find((e) => e.type === 'run_started')
  return { routes: started?.routes ?? [] }
}

export function createDemoSource(delayMs = 800): Source {
  const added: Record<string, RunEvent[]> = {}
  const all = async (runId: string) => [...(await recording(runId)).events, ...(added[runId] ?? [])]

  return {
    demo: true,
    async events(runId, after) {
      const events = await all(runId)
      return { events: events.slice(after), next: events.length, done: true }
    },
    async pick(runId, groupId, route) {
      const { picks } = await recording(runId)
      let result: Result | undefined
      if (route === 'OUT_OF_SCOPE') {
        const now = (await all(runId)).flatMap((e) => (e.type === 'result' && e.result.group_id === groupId ? [e.result] : [])).at(-1)
        result = now && {
          ...now, route: null, action: 'OUT_OF_SCOPE', status: 'skipped', output: null,
          warnings: [], tool_calls: [], model: null, picked_by_human: true,
        }
      } else if (Object.hasOwn(picks, groupId) && Object.hasOwn(picks[groupId], route)) {
        result = picks[groupId][route]
      }
      if (!result) throw new Error('no pick')
      const event: RunEvent = { type: 'result', result }
      window.setTimeout(() => { (added[runId] ??= []).push(event) }, delayMs)
    },
  }
}

export const demoSource = createDemoSource()
