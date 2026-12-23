/**
 * 서버를 부르는 곳.
 *
 * 하는 일
 * 1. fetch를 감싸고, 실패를 {code, message} 모양의 ApiFailure로 바꾼다.
 *
 * 근거: docs/11-api.md
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import type { Demo, EventPage, Meta, RunList, RunRequest } from './types'

export class ApiFailure extends Error {
  code: string
  constructor(code: string, message: string) {
    super(message)
    this.code = code
  }
}

async function request<T>(url: string, body?: unknown): Promise<T> {
  let res: Response
  try {
    res = await fetch(url, body === undefined ? undefined : {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  } catch {
    throw new ApiFailure('network', '서버에 연결하지 못했어요')
  }
  const data: unknown = await res.json().catch(() => null)
  if (!res.ok || data === null || typeof data !== 'object') {
    const e = (data ?? {}) as { code?: unknown; message?: unknown }
    throw new ApiFailure(
      typeof e.code === 'string' ? e.code : 'server_error',
      typeof e.message === 'string' && e.message ? e.message : '서버에서 문제가 생겼어요',
    )
  }
  return data as T
}

const runPath = (runId: string) => `/api/runs/${encodeURIComponent(runId)}`

export const getDemo = () => request<Demo>('/api/demo')
export const getMeta = () => request<Meta>('/api/meta')
export const getRuns = () => request<RunList>('/api/runs')
export const createRun = (body: RunRequest) => request<{ run_id: string }>('/api/runs', body)
export const getEvents = (runId: string, after: number) => request<EventPage>(`${runPath(runId)}/events?after=${after}`)
export const pickRoute = (runId: string, groupId: string, route: string) =>
  request<object>(`${runPath(runId)}/groups/${encodeURIComponent(groupId)}/route`, { route })
