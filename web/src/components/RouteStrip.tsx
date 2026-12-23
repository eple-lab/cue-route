/**
 * 영상 전체의 범주 띠와 색 설명.
 *
 * 하는 일: 조각 길이만큼의 칸을 색으로 칠하고, 누르면 그 시각으로 간다.
 * 근거: docs/mockups/lecture-v1.html
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import type { Segment } from '../api/types'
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
  return (
    <div>
      <div className="strip" role="group" aria-label="영상 전체의 범주">
        {segments.map((s) => {
          const tab = places[s.id] ? findTab(tabs, places[s.id]) : null
          const label = `${clock(s.start)} ${tab?.label ?? '아직 분류 전'}`
          return (
            <button key={s.id} type="button" title={label} aria-label={label} aria-current={current === s.id}
              style={tint(tab?.color ?? '--line', { flex: `${Math.max((s.end ?? length) - s.start, 1)} 0 0` })}
              onClick={() => seek(s.start)} />
          )
        })}
        <span className="head" style={{ left: `${Math.min(100, Math.max(0, (t / length) * 100))}%` }} />
      </div>
      <div className="legend">
        {tabs.map((tab) => <span key={tab.key}><i className="dot" style={tint(tab.color)} />{tab.label}</span>)}
      </div>
    </div>
  )
}
