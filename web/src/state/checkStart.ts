/**
 * 새 강의 입력 검사.
 *
 * 하는 일: 주소와 대본의 모양을 보고 안내 말을 정한다.
 * 근거: docs/mockups/lecture-v1.html · D-0006
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
const URL_OK = /^https:\/\/(www\.youtube\.com\/watch\?(.*&)?v=|youtu\.be\/)[\w-]{11}/
const TEXT_OK = /^\s*(\d{1,2}:)?\d{1,2}:[0-5]\d/

export function checkStart(url: string, text: string, date: string) {
  const okUrl = URL_OK.test(url.trim())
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
