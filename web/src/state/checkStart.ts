/**
 * 새 강의 입력 검사.
 *
 * 하는 일: 주소와 대본의 모양을 보고 안내 말을 정한다.
 * 근거: docs/mockups/lecture-v1.html · D-0006
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
const YOUTUBE_HOSTS = ['youtube.com', 'www.youtube.com', 'm.youtube.com']

/** 서버의 parse_video_id(src/cue_route/transcript.py)와 같은 규칙. 아이디나 포트가 낀 호스트는 목록에 없어 막힌다 */
export function isYouTubeUrl(url: string): boolean {
  const m = /^https:\/\/([^/?#]*)([^?#]*)(?:\?([^#]*))?/i.exec(url.trim())
  if (!m) return false
  const host = m[1].toLowerCase()
  const path = m[2].replace(/^\/+|\/+$/g, '').split('/')
  let id = ''
  if (host === 'youtu.be' && path.length === 1) id = path[0]
  else if (YOUTUBE_HOSTS.includes(host)) {
    if (path.length === 1 && path[0] === 'watch') id = new URLSearchParams(m[3]).getAll('v').find(Boolean) ?? ''
    else if (path.length === 2 && ['embed', 'live', 'shorts'].includes(path[0])) id = path[1]
  }
  return /^[\w-]{11}$/.test(id)
}

const TEXT_OK = /^\s*(\d{1,2}:)?\d{1,2}:[0-5]\d/

export function checkStart(url: string, text: string, date: string) {
  const okUrl = isYouTubeUrl(url)
  const body = text.trim()
  const okText = TEXT_OK.test(body)
  let message = '준비됐어요'
  let error = false
  if (url && !okUrl) [message, error] = ['유튜브 영상 주소를 확인해 주세요', true]
  else if (body && !okText) [message, error] = ['시간이 없는 대본이에요. 유튜브 대본 창에서 시간과 함께 복사해 주세요', true]
  else if (!okUrl || !body) message = '주소와 대본을 넣으면 시작할 수 있어요'
  else if (!date) message = '올린 날을 비우면 “다음 주” 같은 날짜는 계산하지 않아요'
  return { ok: okUrl && okText, message, error }
}
