/**
 * 확장 프로그램이 담은 JSON 읽기.
 *
 * 하는 일
 * 1. 붙여넣은 글이 담은 대본인지 보고, 믿지 않고 모양을 검사한다.
 * 2. 서버가 읽는 두 줄 모양(시각 줄, 글 줄)의 대본으로 바꾼다. 글이 시각처럼 보여도 글로 남는다.
 *
 * 근거: docs/13-transcript-extractor.md 2~4절
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { isYouTubeUrl } from './checkStart'
import { clock } from './view'

const MAX_TEXT = 2_000_000
const MAX_CUES = 20_000
const MAX_TITLE = 200
const MAX_SECONDS = 99 * 3600 + 59 * 60 + 59 // 시각 글의 시 자리는 두 자리까지

export type Bundle =
  | { ok: true; video_url: string; title: string; uploaded_on: string | null; transcript: string; lines: number }
  | { ok: false; message: string }

const fail = (message: string): Bundle => ({ ok: false, message })
const BAD_SHAPE = '담은 대본의 모양이 맞지 않아요. 다시 담아 주세요'
const TOO_LONG = '담은 대본이 너무 길어요'

/** 서버가 줄바꿈으로 보는 글자를 모두 빈칸으로 */
// 조판용 제어 글자까지 일부러 잡는다
// oxlint-disable-next-line no-control-regex
const oneLine = (text: string) => text.replace(/[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]+/g, ' ').trim()

const stamp = (t: number) =>
  t < 3600 ? clock(t) : `${Math.floor(t / 3600)}:${clock(t % 3600).padStart(5, '0')}`

/** 실제 있는 날짜이고 오늘까지일 때만 */
function pastDate(value: unknown): string | null {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return null
  const time = Date.parse(`${value}T00:00:00Z`)
  if (Number.isNaN(time) || new Date(time).toISOString().slice(0, 10) !== value) return null
  const now = new Date()
  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())
  return time <= today ? value : null
}

/** 담은 대본이 아니면(보통 대본) null */
export function parseBundle(text: string): Bundle | null {
  const body = text.trim()
  if (!body.startsWith('{') || !body.includes('cue_route')) return null
  if (body.length > MAX_TEXT) return fail(TOO_LONG)
  let data: Record<string, unknown>
  try {
    data = JSON.parse(body)
  } catch {
    return fail('담은 대본이 중간에 잘린 것 같아요. 다시 담아 주세요')
  }
  const { cue_route, source, video_url, title, uploaded_on, cues } = data
  if (typeof cue_route === 'number' && cue_route !== 1) return fail('새 모양의 대본이에요. cue-route를 새로 고쳐 주세요')
  if (cue_route !== 1) return fail(BAD_SHAPE)
  if (source !== 'youtube') return fail('아직 유튜브 대본만 받을 수 있어요')
  if (typeof video_url !== 'string' || !isYouTubeUrl(video_url)) return fail('담은 대본의 유튜브 영상 주소를 확인해 주세요')
  if (typeof title !== 'string' || !Array.isArray(cues) || cues.length === 0) return fail(BAD_SHAPE)
  if (cues.length > MAX_CUES) return fail(TOO_LONG)

  const lines: string[] = []
  let last = 0
  for (const cue of cues as unknown[]) {
    if (!Array.isArray(cue) || cue.length !== 2) return fail(BAD_SHAPE)
    const [t, words] = cue as unknown[]
    if (typeof t !== 'number' || !Number.isInteger(t) || t < 0 || t > MAX_SECONDS || typeof words !== 'string') return fail(BAD_SHAPE)
    if (t < last) return fail('담은 대본의 시간 순서가 맞지 않아요. 다시 담아 주세요')
    const line = oneLine(words)
    if (!line) return fail(BAD_SHAPE)
    last = t
    lines.push(stamp(t), line)
  }
  return {
    ok: true,
    video_url: video_url.trim(),
    title: Array.from(oneLine(title)).slice(0, MAX_TITLE).join(''),
    uploaded_on: pastDate(uploaded_on),
    transcript: lines.join('\n'),
    lines: cues.length,
  }
}
