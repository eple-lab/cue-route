/**
 * 영상 자리.
 *
 * 하는 일: 유튜브 플레이어를 두고, 재생할 수 없으면 안내와 링크를 보인다.
 * 근거: docs/mockups/lecture-v1.html · D-0007
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import type { RefObject } from 'react'
import { isVideoId, type PlayerProblem } from '../player/useYouTube'

interface Props { videoId: string; holder: RefObject<HTMLDivElement | null>; problem: PlayerProblem | null }

export function Player({ videoId, holder, problem }: Props) {
  return (
    <div className={problem ? 'player off' : 'player'}>
      <div className="frame" ref={holder} hidden={!!problem} />
      {problem && (
        <div className="slide">
          <b>{problem.title}</b>
          <div>{problem.detail}</div>
          {isVideoId(videoId) && (
            <p><a className="btn" href={`https://www.youtube.com/watch?v=${videoId}`} target="_blank" rel="noopener noreferrer">유튜브에서 열기</a></p>
          )}
        </div>
      )}
    </div>
  )
}
