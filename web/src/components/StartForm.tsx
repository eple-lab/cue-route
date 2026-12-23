/**
 * 새 강의 넣기.
 *
 * 하는 일
 * 1. 주소와 대본의 모양을 검사하고 안내한다.
 * 2. 한 번만 보낸다. 오류는 서버가 준 말을 그대로 보인다.
 * 3. 예시를 넣은 뒤 주소나 대본을 바꾸면 예시의 제목과 올린 날은 비운다.
 * 4. 확장 프로그램이 담은 대본을 붙여넣으면 네 칸을 한 번에 채운다.
 *
 * 근거: docs/mockups/lecture-v1.html · D-0006 · docs/13-transcript-extractor.md
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { useRef, useState, type ClipboardEvent, type ReactNode } from 'react'
import { ApiFailure, createRun, getDemo } from '../api/client'
import { parseBundle, type Bundle } from '../state/bundle'
import { checkStart } from '../state/checkStart'

const failText = (e: unknown) => (e instanceof ApiFailure ? e.message : '보내지 못했어요')

export function StartForm({ onStarted, children }: { onStarted: (runId: string) => void; children?: ReactNode }) {
  const [url, setUrl] = useState('')
  const [title, setTitle] = useState('')
  const [date, setDate] = useState('')
  const [text, setText] = useState('')
  const [sending, setSending] = useState(false)
  const [failure, setFailure] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const busy = useRef(false)
  // 예시에서 온 뒤 손대지 않은 칸
  const fromDemo = useRef({ title: false, date: false })
  const check = checkStart(url, text, date)

  const edit = (set: (v: string) => void) => (e: { target: { value: string } }) => {
    set(e.target.value)
    setFailure(null)
    setNotice(null)
  }

  // 주소나 대본이 바뀌면 다른 강의다. 예시의 제목과 날짜를 남기지 않는다
  const editSource = (set: (v: string) => void) => (e: { target: { value: string } }) => {
    edit(set)(e)
    if (fromDemo.current.title) setTitle('')
    if (fromDemo.current.date) setDate('')
    fromDemo.current = { title: false, date: false }
  }
  const editOwn = (name: 'title' | 'date', set: (v: string) => void) => (e: { target: { value: string } }) => {
    edit(set)(e)
    fromDemo.current[name] = false
  }

  const take = (bundle: Bundle) => {
    setNotice(null)
    if (!bundle.ok) return setFailure(bundle.message)
    setUrl(bundle.video_url)
    setTitle(bundle.title)
    setDate(bundle.uploaded_on ?? '')
    setText(bundle.transcript)
    fromDemo.current = { title: false, date: false }
    setFailure(null)
    setNotice(`대본 ${bundle.lines}줄을 담아 왔어요`)
  }
  const pasteText = (e: ClipboardEvent<HTMLTextAreaElement>) => {
    const bundle = parseBundle(e.clipboardData.getData('text'))
    if (!bundle) return
    e.preventDefault()
    take(bundle)
  }
  const typeText = (e: { target: { value: string } }) => {
    const bundle = parseBundle(e.target.value)
    if (bundle?.ok) return take(bundle)
    editSource(setText)(e)
    if (bundle) take(bundle)
  }

  const fill = async () => {
    try {
      const d = await getDemo()
      setUrl(d.video_url ?? '')
      setDate(d.uploaded_on ?? '')
      setText(d.transcript ?? '')
      setTitle(d.title ?? '')
      fromDemo.current = { title: true, date: true }
      setFailure(null)
      setNotice(null)
    } catch (e) {
      setFailure(failText(e))
    }
  }

  const start = async () => {
    if (busy.current || !check.ok) return
    busy.current = true
    setSending(true)
    setFailure(null)
    try {
      const { run_id } = await createRun({
        video_url: url.trim(),
        transcript: text,
        uploaded_on: date || null,
        title: title.trim(),
      })
      onStarted(run_id)
    } catch (e) {
      setFailure(failText(e))
    } finally {
      busy.current = false
      setSending(false)
    }
  }

  return (
    <main className="start">
      <form className="form" onSubmit={(e) => { e.preventDefault(); void start() }}>
        <h1>강의 대본을 넣으면 개념, 질문, 할 일로 나눠 정리해요</h1>
        <div className="two">
          <label><b>유튜브 주소</b>
            <input type="text" value={url} onChange={editSource(setUrl)} placeholder="https://www.youtube.com/watch?v=…" />
          </label>
          <label><b>영상 올린 날 <small>(선택)</small></b>
            <input type="date" value={date} onChange={editOwn('date', setDate)} />
          </label>
        </div>
        <label><b>강의 제목 <small>(선택)</small></b>
          <input type="text" value={title} onChange={editOwn('title', setTitle)} maxLength={200} placeholder="예: 데이터 분석 기획 1강" />
        </label>
        <label><b>대본</b>
          <textarea value={text} onChange={typeText} onPaste={pasteText} placeholder={'0:03\n자 안녕하세요 오늘은…\n0:09\n…'} />
          <small>유튜브 영상 설명에서 ‘스크립트 표시’를 누르고, 나온 글을 시간까지 모두 복사해 붙여넣으세요.
            <br />확장 프로그램으로 담은 대본도 여기에 붙여넣으면 돼요.</small>
        </label>
        <div className="foot">
          <button type="submit" className="btn main" disabled={!check.ok || sending}>{sending ? '보내는 중…' : '정리 시작'}</button>
          <button type="button" className="btn" onClick={fill} disabled={sending}>예시 대본 넣기</button>
          <span role="status" className={failure || check.error ? 'err' : 'hint'}>{failure ?? notice ?? check.message}</span>
        </div>
        <p className="hint">대본은 분류와 정리를 위해 AI 서비스로 보내져요. 비공개 강의나 개인정보가 든 대본은 넣지 마세요.</p>
      </form>
      {children}
    </main>
  )
}
