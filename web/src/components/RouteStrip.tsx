/**
 * 영상 전체의 범주 띠와 색 설명.
 *
 * 하는 일: 조각 길이만큼의 칸을 색으로 칠하고, 누르면 그 시각으로 간다.
 * 근거: docs/mockups/lecture-v1.html
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 * 2026-12-23  eple-lab (Claude)  긴 강의에서 칸을 넘쳐 손잡이가 안 움직이던 문제 — 같은 범주를 잇고 비율로 놓음
 */
import type { MouseEvent } from 'react'
import type { Segment } from '../api/types'
import { toRuns, type Run } from '../state/runs'
import { clock, findTab, tint, type Tab } from '../state/view'

interface Props {
  segments: Segment[]
  places: Record<string, string | null>
  tabs: Tab[]
  length: number
  t: number
  current?: string
  seek: (t: number) => void
}

export function RouteStrip({ segments, places, tabs, length, t, current, seek }: Props) {
  const percent = (v: number) => `${Math.min(100, Math.max(0, (v / Math.max(length, 1)) * 100))}%`

  // 마우스로 누르면 그 자리의 시각으로, 키보드로 누르면 칸의 처음으로
  const jump = (e: MouseEvent<HTMLButtonElement>, run: Run) => {
    const box = e.currentTarget.getBoundingClientRect()
    const ratio = e.detail && box.width ? Math.min(1, Math.max(0, (e.clientX - box.left) / box.width)) : 0
    const at = run.start + ratio * (run.end - run.start)
    seek(segments.findLast((s) => run.ids.includes(s.id) && s.start <= at)?.start ?? run.start)
  }

  return (
    <div>
      <div className="strip" role="group" aria-label="영상 전체의 범주">
        {toRuns(segments, places, length).map((run) => {
          const tab = run.place ? findTab(tabs, run.place) : null
          const label = `${clock(run.start)} ${tab?.label ?? '아직 분류 전'}`
          return (
            <button key={run.ids[0]} type="button" title={label} aria-label={label}
              aria-current={current !== undefined && run.ids.includes(current)}
              style={tint(tab?.color ?? '--line', { left: percent(run.start), width: percent(run.end - run.start) })}
              onClick={(e) => jump(e, run)} />
          )
        })}
        <span className="head" style={{ left: percent(t) }} />
      </div>
      <div className="legend">
        {tabs.map((tab) => <span key={tab.key}><i className="dot" style={tint(tab.color)} />{tab.label}</span>)}
      </div>
    </div>
  )
}
