/**
 * 브라우저 저장소. 막혀 있어도 화면은 돈다.
 *
 * 하는 일: 읽기와 쓰기를 감싼다. 저장이 막히면 열려 있는 동안 메모리에만 둔다.
 * 근거: docs/mockups/lecture-v1.html
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
const memory = new Map<string, string>()

export function load(key: string): string | null {
  const kept = memory.get(key)
  if (kept !== undefined) return kept
  try {
    return window.localStorage.getItem(key)
  } catch {
    return null
  }
}

export function save(key: string, value: string): void {
  memory.set(key, value)
  try {
    window.localStorage.setItem(key, value)
  } catch {
    // 저장이 막힌 브라우저에서는 메모리에만 남는다
  }
}
