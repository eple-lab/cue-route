/**
 * 유튜브 IFrame 플레이어.
 *
 * 하는 일
 * 1. API 스크립트를 한 번만 불러온다.
 * 2. 플레이어를 만들고 재생 시각을 0.25초마다 읽는다.
 * 3. 재생 막대로 옮겨 시각이 뛴 것을 알린다.
 *
 * 근거: docs/poc/03-player-sync.md · D-0007
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { isJump } from '../state/scroll'

interface YTPlayer {
  getCurrentTime(): number
  seekTo(seconds: number, allowSeekAhead: boolean): void
  destroy(): void
}
interface YTApi {
  Player: new (el: HTMLElement, options: object) => YTPlayer
}
declare global {
  interface Window {
    YT?: YTApi
    onYouTubeIframeAPIReady?: () => void
  }
}

let loading: Promise<YTApi> | null = null

function loadApi(): Promise<YTApi> {
  if (window.YT?.Player) return Promise.resolve(window.YT)
  loading ??= new Promise<YTApi>((resolve, reject) => {
    const script = document.createElement('script')
    const fail = () => {
      loading = null
      script.remove()
      reject(new Error('youtube'))
    }
    const timer = window.setTimeout(fail, 10000)
    window.onYouTubeIframeAPIReady = () => {
      window.clearTimeout(timer)
      if (window.YT) resolve(window.YT)
    }
    script.src = 'https://www.youtube.com/iframe_api'
    script.onerror = () => {
      window.clearTimeout(timer)
      fail()
    }
    document.head.append(script)
  })
  return loading
}

export const isVideoId = (id: string) => /^[\w-]{11}$/.test(id)

export interface PlayerProblem { title: string; detail: string }

const BLOCKED = { title: '이 영상은 여기서 재생할 수 없어요', detail: '퍼가기를 막았거나 없는 영상이에요. 대본 정리는 그대로 쓸 수 있어요.' }
const ERRORS: Record<number, string> = {
  2: '영상 주소가 잘못됐어요', 5: '이 영상은 재생할 수 없어요', 100: '없거나 비공개인 영상이에요',
  153: '페이지 주소 정보가 없어 재생할 수 없어요',
}
const problemFor = (code: number): PlayerProblem =>
  code === 101 || code === 150 ? BLOCKED
    : { title: ERRORS[code] ?? '영상을 재생하다가 문제가 생겼어요', detail: '대본 정리는 그대로 쓸 수 있어요.' }

/** holder 안에 플레이어를 만든다. 안쪽 요소는 React가 아니라 유튜브가 바꾼다. */
export function useYouTube(videoId: string, onTime: (seconds: number, jumped: boolean) => void) {
  const holder = useRef<HTMLDivElement>(null)
  const player = useRef<YTPlayer | null>(null)
  // 화면에서 누른 자리. 플레이어가 그리로 가는 것은 뛴 것으로 치지 않는다
  const own = useRef<{ to: number; at: number } | null>(null)
  const [problem, setProblem] = useState<PlayerProblem | null>(isVideoId(videoId) ? null : BLOCKED)

  useEffect(() => {
    const box = holder.current
    if (!box || !isVideoId(videoId)) return
    let stopped = false
    let timer: number | undefined
    let made: YTPlayer | null = null
    loadApi().then((api) => {
      if (stopped) return
      const el = document.createElement('div')
      box.replaceChildren(el)
      let last: number | null = null
      let seen = 0
      const read = () => {
        const now = made?.getCurrentTime()
        if (typeof now !== 'number') return
        const elapsed = (Date.now() - seen) / 1000
        seen = Date.now()
        // 값이 바뀔 때만 알린다. 멈춘 동안 누른 줄이 덮이지 않는다.
        if (now === last) return
        const from = last
        last = now
        // 불러온 직후의 첫 값은 뛴 것이 아니다. 0초는 알리지 않는다
        if (from === null) {
          if (now !== 0) onTime(now, false)
          return
        }
        const mine = own.current
        const arrived = !!mine && Math.abs(now - mine.to) <= 3
        const echo = arrived || (!!mine && Date.now() - mine.at < 1500)
        if (arrived || !echo) own.current = null
        onTime(now, !echo && isJump(from, now, elapsed))
      }
      made = new api.Player(el, {
        videoId,
        width: '100%',
        height: '100%',
        playerVars: { origin: window.location.origin, playsinline: 1 },
        events: {
          onReady: () => {
            if (stopped) return
            player.current = made
            timer = window.setInterval(read, 250)
          },
          onError: (e: { data: number }) => { if (!stopped) setProblem(problemFor(e.data)) },
        },
      })
    }).catch(() => {
      if (!stopped) setProblem({ title: '영상 플레이어를 불러오지 못했어요', detail: '대본 정리는 그대로 쓸 수 있어요.' })
    })
    return () => {
      stopped = true
      window.clearInterval(timer)
      player.current = null
      made?.destroy()
      box.replaceChildren()
    }
  }, [videoId, onTime])

  const seek = useCallback((seconds: number) => {
    own.current = { to: seconds, at: Date.now() }
    player.current?.seekTo(seconds, true)
  }, [])
  return { holder, problem, seek }
}
