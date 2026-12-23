/**
 * 정리 결과 카드.
 *
 * 하는 일
 * 1. 할 일, 질문과 답, 개념 노트, 범위 밖, 정리 실패를 보여 준다.
 * 2. "왜 여기로 왔나요"에 범주, 확신도, 매뉴얼 번호, 원문, 부른 도구를 보인다.
 *
 * 근거: docs/mockups/lecture-v1.html · D-0013
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import type { ChecklistItem, Cue, Decision, Result } from '../api/types'
import { OUT } from '../state/run'
import { findTab, koreanDate, originalText, tint, toolText, type Tab } from '../state/view'
import { Tag, TimeChip } from './common'

export interface CardContext {
  tabs: Tab[]
  cues: Record<string, Cue[]>
  decisions: Record<string, Decision>
  seek: (t: number) => void
}

export function Why({ result, ctx }: { result: Result; ctx: CardContext }) {
  return (
    <details>
      <summary>왜 여기로 왔나요</summary>
      {result.segment_ids.map((id) => {
        const d = ctx.decisions[id]
        if (!d) return null
        return (
          <p key={id}>
            {d.route ? findTab(ctx.tabs, d.route).label : '분류 못 함'} · 확신도 {d.confidence.toFixed(2)}
            {d.rule ? ` · 매뉴얼 ${d.rule}` : ''}
          </p>
        )
      })}
      {result.picked_by_human && <p>사람이 범주를 골랐어요</p>}
      <p>원문: {originalText(result, ctx.cues)}</p>
      <p>부른 도구: {result.tool_calls.length ? result.tool_calls.map(toolText).join(', ') : '없음'}</p>
    </details>
  )
}

const STATUS_TAG: Record<ChecklistItem['status'], [string, string | null] | null> = {
  dated: null,
  past: ['지난 일정', '--review'],
  no_deadline: ['해 보기 · 기한 없음', null],
  needs_check: ['날짜 확인 필요', '--review'],
}

function dueText(item: ChecklistItem): string {
  if (!item.due_date) return item.due_text ? `“${item.due_text}”` : ''
  const from = item.due_text ? `“${item.due_text}” → ` : ''
  return `${from}${koreanDate(item.due_date)} (영상 올린 날 기준)`
}

export function ResultCard({ result, now, ctx }: { result: Result; now: boolean; ctx: CardContext }) {
  const out = result.action === OUT
  const color = findTab(ctx.tabs, out ? OUT : result.route).color
  const chip = <TimeChip t={result.start} seek={ctx.seek} />
  const output = result.output

  let body
  if (out) {
    body = <div className="row"><p>{originalText(result, ctx.cues)}</p>{chip}</div>
  } else if (result.status === 'failed' || !output) {
    body = (
      <>
        <div className="row">
          <h3>{result.status === 'failed' ? '이 부분은 정리하지 못했어요' : '정리하지 않은 부분이에요'}</h3>{chip}
        </div>
        <p className="quote">{originalText(result, ctx.cues)}</p>
      </>
    )
  } else if (output.kind === 'checklist') {
    body = output.items.map((item, i) => {
      const tag = STATUS_TAG[item.status]
      return (
        <div className="check" key={i}>
          <input type="checkbox" aria-label={`${item.task} 끝냄`} />
          <div>
            <h3>{item.task}</h3>
            {dueText(item) && <p>{dueText(item)}</p>}
            {tag && <div className="tags"><Tag color={tag[1] ?? color}>{tag[0]}</Tag></div>}
          </div>
          {chip}
        </div>
      )
    })
  } else if (output.kind === 'qa_pairs') {
    body = output.pairs.map((pair, i) => (
      <div className="pair" key={i}>
        <div className="row"><h3>{pair.question}</h3>{i === 0 && chip}</div>
        <p>{pair.answer || '대본에 답이 없어요'}</p>
      </div>
    ))
  } else {
    body = (
      <>
        <div className="row"><h3>{output.title}</h3>{chip}</div>
        <p className="body">{output.body}</p>
        {output.formulas.map((f, i) => <p className="formula" key={i}>{f}</p>)}
        {output.analogy && <p>비유: {output.analogy}</p>}
        {output.exam_emphasis && <div className="tags"><Tag color={color}>시험 강조</Tag></div>}
      </>
    )
  }

  return (
    <article className={now ? 'card now' : 'card'} style={tint(color)}>
      {body}
      {result.warnings.map((w, i) => <p className="warn" key={i}>주의: {w}</p>)}
      {!out && <Why result={result} ctx={ctx} />}
    </article>
  )
}
