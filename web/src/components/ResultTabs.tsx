/**
 * 범주별 탭.
 *
 * 하는 일: 범주마다 건수를 보이고, 지금 나오는 내용이 있는 탭에 점을 붙인다. 탭을 저절로 바꾸지는 않는다.
 * 근거: docs/mockups/README.md
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { REVIEW } from '../state/run'
import { tint, type Tab } from '../state/view'

interface Props {
  tabs: Tab[]
  selected: string
  counts: Record<string, number>
  now: string | null
  select: (key: string) => void
}

export function ResultTabs({ tabs, selected, counts, now, select }: Props) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((tab) => (
        <button key={tab.key} type="button" role="tab" id={`tab-${tab.key}`} aria-controls="cards"
          aria-selected={selected === tab.key} className={now === tab.key ? 'now' : undefined}
          title={now === tab.key ? '지금 나오는 내용이 여기에 있어요' : undefined}
          style={tint(tab.color)} onClick={() => select(tab.key)}>
          {tab.name}
          <span className={tab.key === REVIEW && counts[tab.key] ? 'badge num hot' : 'badge num'}>{counts[tab.key] ?? 0}</span>
        </button>
      ))}
    </div>
  )
}
