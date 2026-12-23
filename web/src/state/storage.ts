/**
 * 브라우저 저장소. 막혀 있어도 화면은 돈다.
 *
 * 하는 일: 읽기와 쓰기를 감싼다.
 * 근거: docs/mockups/lecture-v1.html
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
export function load(key: string): string | null {
  try {
    return window.localStorage.getItem(key)
  } catch {
    return null
  }
}

export function save(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value)
  } catch {
    // 저장이 막힌 브라우저에서는 기억하지 않는다
  }
}
