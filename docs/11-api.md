# 서버와 화면의 약속

모양의 정본은 `src/cue_route/models.py`이고, 화면 쪽 타입은 `web/src/api/types.ts`다. 둘을 함께 고친다.

## 1. 주소
| 주소 | 받는 것 | 주는 것 |
| --- | --- | --- |
| `GET /api/meta` | | `Meta`: 라우터, 모델, 라우팅만 확인 여부, 범주, 기준값 |
| `GET /api/demo` | | `Demo`: 직접 쓴 데모 대본, 주소, 올린 날 |
| `GET /api/runs` | | `RunList`: 지난 강의를 새것부터 200개까지. 건수는 사람이 고른 뒤의 값 |
| `POST /api/runs` | `RunRequest`: `video_url`, `transcript`, `uploaded_on`(없으면 `null`), `title` | 201 `{run_id}` |
| `GET /api/runs/{run_id}/events?after=N` | N: 이미 받은 사건 수 | `EventPage`: `events`, `next`, `done` |
| `POST /api/runs/{run_id}/groups/{group_id}/route` | `{route}`: 범주 이름 또는 `OUT_OF_SCOPE`. 검토 대기이거나 실패한 묶음만 | 202 `{}`. 결과는 사건으로 온다 |

- 화면은 0.7초마다 `events`를 묻는다. `done`이면 멈추고, 범주를 고른 뒤에는 그 묶음의 새 `result`가 올 때까지 다시 묻는다.
- 묻고 답하는 방식을 고른 이유: 새로고침해도 처음부터 다시 받을 수 있고, 공개 데모는 같은 사건을 파일에서 읽으면 된다([D-0014](decisions/0014-demo-scope.md)).

## 2. 오류
항상 `{code, message}`. `message`는 화면에 그대로 보인다.

| 상태 | `code` | 때 |
| --- | --- | --- |
| 400 | `bad_url`, `bad_transcript`, `bad_date`, `bad_route`, `bad_request` | 입력이 잘못됨 |
| 404 | `not_found` | 없는 실행이나 묶음 |
| 409 | `busy` | 이미 정리하는 중 |
| 403 | `forbidden` | 허용하지 않은 주소에서 온 요청 |
| 413 | `bad_transcript` | 보낸 내용이 1MB를 넘음 |
| 500 | `server_error` | 그 밖. 자세한 내용은 보이지 않는다 |

## 3. 사건의 순서
1. `run_started` 한 번. 대본과 조각이 모두 들어 있어 화면이 바로 그릴 수 있다.
2. 조각마다 `decision`, 이어서 `outcome`.
3. 묶음마다 `result`. 이웃한 조각의 범주가 모두 정해지면 나온다. 검토 대기는 조각 하나가 한 묶음이다.
4. `run_finished` 또는 `run_failed`.
5. 사람이 범주를 고르면 같은 `group_id`의 `result`가 다시 온다. 나중 것이 이긴다.
