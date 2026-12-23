/**
 * 정리 결과 카드.
 *
 * 하는 일
 * 1. 할 일, 질문과 답, 개념 노트, 범위 밖, 정리 실패를 보여 준다.
 * 2. "왜 여기로 왔나요"에 범주, 확신도, 매뉴얼 번호, 원문, 부른 도구를 보인다.
 *
 * 3. 정리 실패는 다시 시도, 할 일 체크는 기억, 시키는 말이 든 조각은 알린다.
 *
 * 근거: docs/mockups/lecture-v1.html · D-0013
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { useState } from 'react'
import type { ChecklistItem, Cue, Decision, Result } from '../api/types'
import { OUT } from '../state/run'
import { load, save } from '../state/storage'
import { findTab, FLAG_TEXT, koreanDate, originalText, tint, toolText, type Tab } from '../state/view'
import { Tag, TimeChip } from './common'

/** 모델이 쓴 **굵게**만 살린다. 다른 꾸밈 글자는 글 그대로 둔다. */
const bold = (text: string) => text.split(/\*\*([^*\n]+)\*\*/).map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part))

export interface CardContext {
  runId: string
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

export function FlagNotice({ result, ctx }: { result: Result; ctx: CardContext }) {
  if (!result.segment_ids.some((id) => ctx.decisions[id]?.flagged)) return null
  return <p className="warn">{FLAG_TEXT}</p>
}

function DoneBox({ id, task }: { id: string; task: string }) {
  const key = `cue-route-done:${id}`
  const [done, setDone] = useState(() => load(key) === '1')
  return (
    <input type="checkbox" aria-label={`${task} 끝냄`} checked={done}
      onChange={(e) => {
        setDone(e.target.checked)
        save(key, e.target.checked ? '1' : '0')
      }} />
  )
}

interface CardProps { result: Result; now: boolean; frozen: boolean; ctx: CardContext; retry?: () => void }

export function ResultCard({ result, now, frozen, ctx, retry }: CardProps) {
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
        {retry && <div className="pick"><button type="button" className="btn" disabled={frozen} onClick={retry}>다시 시도</button></div>}
      </>
    )
  } else if (output.kind === 'checklist') {
    body = output.items.map((item, i) => {
      const tag = STATUS_TAG[item.status]
      return (
        <div className="check" key={i}>
          <DoneBox id={`${ctx.runId}:${result.group_id}:${i}`} task={item.task} />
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
        <p className="body">{bold(output.body)}</p>
        {output.formulas.map((f, i) => <p className="formula" key={i}>{f}</p>)}
        {output.analogy && <p>비유: {output.analogy}</p>}
        {output.exam_emphasis && <div className="tags"><Tag color={color}>시험 강조</Tag></div>}
      </>
    )
  }

  return (
    <article className={now ? 'card now' : 'card'} style={tint(color)}>
      {body}
      <FlagNotice result={result} ctx={ctx} />
      {result.warnings.map((w, i) => <p className="warn" key={i}>주의: {w}</p>)}
      {!out && <Why result={result} ctx={ctx} />}
    </article>
  )
}
