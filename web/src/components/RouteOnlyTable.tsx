/**
 * 라우팅만 확인하는 표.
 *
 * 하는 일: 조각마다 보낸 곳, 확신도, 농담, 뜻 모름을 보인다.
 * 근거: D-0017
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import type { Segment } from '../api/types'
import { findTab, FLAG_TEXT } from '../state/view'
import type { CardContext } from './Cards'
import { Tag, TimeChip } from './common'

interface Props { segments: Segment[]; places: Record<string, string>; ctx: CardContext }

export function RouteOnlyTable({ segments, places, ctx }: Props) {
  return (
    <div className="card scroll">
      <table>
        <thead>
          <tr>{['시각', '조각', '보낸 곳', '확신도', '농담', '뜻 모름'].map((h) => <th key={h}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {segments.filter((s) => ctx.decisions[s.id]).map((s) => {
            const d = ctx.decisions[s.id]
            const tab = findTab(ctx.tabs, places[s.id])
            return (
              <tr key={s.id}>
                <td className="num"><TimeChip t={s.start} seek={ctx.seek} /></td>
                <td>
                  {s.text.length > 44 ? `${s.text.slice(0, 44)}…` : s.text}
                  {d.flagged && <div className="warn">{FLAG_TEXT}</div>}
                </td>
                <td><Tag color={tab.color}>{tab.label}</Tag></td>
                <td className="num">{d.confidence.toFixed(2)}</td>
                <td className="num">{d.joke.toFixed(2)}</td>
                <td className="num">{d.unclear.toFixed(2)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
