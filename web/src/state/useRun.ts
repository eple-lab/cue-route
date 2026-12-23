/**
 * 사건을 받아 오는 훅.
 *
 * 하는 일
 * 1. 0.7초마다 새 사건을 묻는다. 끝났고 기다리는 것이 없으면 멈춘다.
 * 2. 사람이 고른 범주를 보내고, 실패하면 되돌린다.
 * 3. 실행이 끝났는데 60초 동안 결과가 없으면 고르기를 되돌린다.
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

const PICK_LIMIT_MS = 60000

export function useRun(source: Source, runId: string, pollMs = 700) {
  const [state, dispatch] = useReducer(runReducer, initialRun)
  const [loadError, setLoadError] = useState<string | null>(null)
  const next = useRef(0)
  const [expired, setExpired] = useState<string | null>(null)
  const timers = useRef(new Map<string, number>())

  const active = !state.done || Object.keys(state.picking).length > 0

  useEffect(() => {
    for (const [id, timer] of timers.current) {
      if (state.done && id in state.picking) continue
      window.clearTimeout(timer)
      timers.current.delete(id)
    }
    if (!state.done) return
    for (const id of Object.keys(state.picking)) {
      if (timers.current.has(id)) continue
      timers.current.set(id, window.setTimeout(() => {
        dispatch({ type: 'pickFailed', groupId: id })
        setExpired('시간이 너무 걸려요. 다시 골라 주세요')
      }, PICK_LIMIT_MS))
    }
  }, [state.done, state.picking])

  useEffect(() => {
    const running = timers.current
    return () => {
      for (const timer of running.values()) window.clearTimeout(timer)
      running.clear()
    }
  }, [])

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
    setExpired(null)
    dispatch({ type: 'pick', groupId, route })
    try {
      await source.pick(runId, groupId, route)
      return null
    } catch (e) {
      dispatch({ type: 'pickFailed', groupId })
      return e instanceof ApiFailure ? e.message : '고른 범주를 보내지 못했어요'
    }
  }, [source, runId])

  return { state, loadError, expired, pick }
}
