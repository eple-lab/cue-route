/**
 * 사건을 받아 오는 훅.
 *
 * 하는 일
 * 1. 0.7초마다 새 사건을 묻는다. 끝났고 기다리는 것이 없으면 멈춘다.
 * 2. 사람이 고른 범주를 보내고, 실패하면 되돌린다.
 *
 * 근거: docs/11-api.md 1절
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import { ApiFailure } from '../api/client'
import type { Source } from '../api/source'
import { initialRun, runReducer } from './run'

export function useRun(source: Source, runId: string, pollMs = 700) {
  const [state, dispatch] = useReducer(runReducer, initialRun)
  const [loadError, setLoadError] = useState<string | null>(null)
  const next = useRef(0)

  const active = (!state.done && !state.failed) || Object.keys(state.picking).length > 0

  useEffect(() => {
    if (!active) return
    let stopped = false
    let timer: number | undefined
    const poll = async () => {
      const after = next.current
      try {
        const page = await source.events(runId, after)
        if (stopped) return
        next.current = page.next
        dispatch({ type: 'page', after, page })
        setLoadError(null)
      } catch (e) {
        if (stopped) return
        setLoadError(e instanceof ApiFailure ? e.message : '결과를 읽지 못했어요')
        if (e instanceof ApiFailure && e.code === 'not_found') return
      }
      timer = window.setTimeout(poll, pollMs)
    }
    void poll()
    return () => {
      stopped = true
      window.clearTimeout(timer)
    }
  }, [active, source, runId, pollMs])

  /** 성공하면 null, 실패하면 보일 말 */
  const pick = useCallback(async (groupId: string, route: string): Promise<string | null> => {
    dispatch({ type: 'pick', groupId, route })
    try {
      await source.pick(runId, groupId, route)
      return null
    } catch (e) {
      dispatch({ type: 'pickFailed', groupId })
      return e instanceof ApiFailure ? e.message : '고른 범주를 보내지 못했어요'
    }
  }, [source, runId])

  return { state, loadError, pick }
}
