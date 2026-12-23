"""HTML 보고서. 한 파일로 열리고 밖의 주소를 부르지 않는다.

하는 일
1. run_html: 강의 한 번의 실행 사건 목록을 보고서로 만든다(조각 표, 정리 결과 카드).
2. eval_html: 평가 한 번의 요약, 혼동 행렬, 확신도 기준 표, 행 표를 만든다. 이전 평가와 비교해 바뀐 행을 표시한다.
3. 모든 값은 html.escape(quote=True)로 쓴다. 대본과 모델의 글은 글자로만 들어간다.

근거: docs/decisions/0015-run-logs.md · docs/11-api.md 3절 · poc/poc06_decisions_router.py의 report()

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""

from __future__ import annotations

import html
from collections.abc import Iterable

from cue_route.models import OUT_OF_SCOPE, REVIEW

ROUTE_LABELS = {
    "TASK": "할 일·일정",
    "QNA": "질의응답",
    "CONCEPT": "개념·이론",
    OUT_OF_SCOPE: "범위 밖",
    REVIEW: "검토 대기",
}
ACTION_LABELS = {"HANDLE": "자동 처리", REVIEW: "검토 대기", OUT_OF_SCOPE: "범위 밖"}
HANDOFF_LABELS = {
    "low_confidence": "확신도 낮음",
    "unclear": "뜻 모름",
    "refused": "모델이 거절",
    "joke_task": "농담 구간",
    "router_error": "라우터 오류",
    "unknown_route": "모르는 범주",
}
STATUS_LABELS = {"done": "정리 끝", "failed": "정리 실패", "skipped": "정리 안 함"}
DUE_LABELS = {"dated": "날짜 있음", "past": "지난 일정", "no_deadline": "일정 없음", "needs_check": "확인 필요"}

CSS = """
[hidden]{display:none!important}
*{box-sizing:border-box}
body{font:15px/1.5 system-ui,"Malgun Gothic",sans-serif;margin:0;color:#1d2430;background:#fff}
main{max-width:1440px;margin:0 auto;padding:24px}
h1{font-size:22px;margin:0 0 12px}
h2{font-size:17px;margin:28px 0 10px}
h3{font-size:15px;margin:6px 0}
p{margin:6px 0}
small{display:block;color:#5b6575}
.muted{color:#5b6575}
.meta{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:8px;margin:0 0 12px}
.meta div,.stat{border:1px solid #dfe3ea;border-radius:8px;padding:8px 12px}
.meta dt{color:#5b6575;font-size:13px}
.meta dd{margin:0;word-break:break-all}
.stats{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}
.stat{min-width:120px}
.stat b{display:block;font-size:20px}
.stat span{color:#5b6575;font-size:13px}
.banner{padding:10px 12px;border-radius:8px;background:#f3f5f8;margin:8px 0}
.banner.fail{background:#fff1ee;color:#b42318;font-weight:600}
.filters{margin:8px 0 12px}
button{font:inherit;padding:6px 14px;margin:0 6px 8px 0;border:1px solid #aab3c2;border-radius:6px;background:#fff;color:#1d2430;cursor:pointer}
button[aria-pressed="true"]{background:#0d9488;border-color:#0d9488;color:#fff}
.wrap{overflow-x:auto;border:1px solid #dfe3ea;border-radius:8px}
table{border-collapse:collapse;width:100%}
table.wide{min-width:920px}
th,td{text-align:left;vertical-align:top;padding:8px 10px;border-bottom:1px solid #dfe3ea}
th{background:#f3f5f8;white-space:nowrap}
td{overflow-wrap:anywhere}
td.num{white-space:nowrap}
td.diag{background:#e6f6f3;font-weight:600}
tr[data-problem="1"],tr[data-wrong="1"]{background:#fff1ee}
tr[data-handoff="1"]{background:#f0f7ff}
tr[data-changed="1"]{background:#fff8e1}
.tag{display:inline-block;padding:0 6px;border-radius:4px;font-size:12px;background:#1d2430;color:#fff;margin-right:4px}
.tag.bad{background:#b42318}
.tag.warn{background:#8a4b00}
.tag.changed{background:#7c3aed}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}
.card{border:1px solid #dfe3ea;border-radius:8px;padding:12px;min-width:0}
.card[data-problem="1"]{border-color:#b42318}
.card[data-handoff="1"]{border-left:4px solid #0d9488}
.card header{margin-bottom:6px}
.state{color:#5b6575;font-size:13px;margin-left:4px}
ul.list{padding-left:18px;margin:4px 0}
ul.list li{margin-bottom:6px;overflow-wrap:anywhere}
ul.warn{color:#8a4b00;padding-left:18px;margin:6px 0}
code{background:#f3f5f8;padding:0 4px;border-radius:4px}
@media (max-width:640px){main{padding:14px}.meta{grid-template-columns:1fr 1fr}}
"""

# 버튼이 data-f 값을 가진 요소의 data 속성 이름과 맞춘다. 전체는 "all".
FILTER_JS = """
(function(){
  var bs=[].slice.call(document.querySelectorAll("button[data-f]"));
  function show(k){
    document.querySelectorAll("[data-row]").forEach(function(el){
      el.hidden = k !== "all" && el.dataset[k] !== "1";
    });
    bs.forEach(function(b){ b.setAttribute("aria-pressed", String(b.dataset.f === k)); });
  }
  bs.forEach(function(b){ b.addEventListener("click", function(){ show(b.dataset.f); }); });
  show("all");
})();
"""


def _e(value: object) -> str:
    return html.escape(str(value), quote=True)


def _route_label(route: str | None) -> str:
    if route is None:
        return "없음"
    return ROUTE_LABELS.get(route, route)


def _clock(seconds: object) -> str:
    total = int(seconds or 0)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


def _ratio(value: object) -> str:
    return "-" if value is None else f"{float(value):.2f}"


def _pct(value: object) -> str:
    return "-" if value is None else f"{float(value) * 100:.1f}%"


def _last(events: Iterable[dict], kind: str) -> dict | None:
    found = None
    for ev in events:
        if ev.get("type") == kind:
            found = ev
    return found


def _stat(value: object, label: str) -> str:
    return f'<div class="stat"><b>{_e(value)}</b><span>{_e(label)}</span></div>'


def _filters(items: list[tuple[str, str]]) -> str:
    buttons = []
    for key, label in items:
        pressed = "true" if key == "all" else "false"
        buttons.append(f'<button type="button" data-f="{key}" aria-pressed="{pressed}">{_e(label)}</button>')
    return '<nav class="filters">' + "".join(buttons) + "</nav>"


def _page(title: str, body: str) -> str:
    return (
        '<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{_e(title)}</title><style>{CSS}</style></head>"
        f"<body><main>{body}</main><script>{FILTER_JS}</script></body></html>"
    )


# --- 실행 보고서 ---

def _output_html(output: dict | None) -> str:
    if not output:
        return '<p class="muted">정리하지 않고 넘겼어요.</p>'
    kind = output.get("kind")
    if kind == "checklist":
        items = []
        for it in output.get("items", []):
            due = it.get("due_text") or "기한 말 없음"
            if it.get("due_date"):
                due += f" ({it['due_date']})"
            status = DUE_LABELS.get(it.get("status"), str(it.get("status")))
            items.append(f"<li><b>{_e(it.get('task'))}</b><small>{_e(due)} · {_e(status)}</small></li>")
        return '<ul class="list">' + "".join(items) + "</ul>"
    if kind == "qa_pairs":
        items = []
        for pair in output.get("pairs", []):
            answer = pair.get("answer") or "원문에 답이 없어요"
            items.append(f"<li><p><b>질문</b> {_e(pair.get('question'))}</p><p><b>답</b> {_e(answer)}</p></li>")
        return '<ul class="list">' + "".join(items) + "</ul>"
    if kind == "concept_note":
        parts = [f"<h3>{_e(output.get('title'))}</h3>", f"<p>{_e(output.get('body'))}</p>"]
        if output.get("analogy"):
            parts.append(f"<p><b>비유</b> {_e(output['analogy'])}</p>")
        if output.get("formulas"):
            parts.append("<p>" + " ".join(f"<code>{_e(x)}</code>" for x in output["formulas"]) + "</p>")
        if output.get("exam_emphasis"):
            parts.append('<p><span class="tag warn">시험 강조</span></p>')
        return "".join(parts)
    return '<p class="muted">알 수 없는 결과 형식이에요.</p>'


def _card_html(res: dict) -> str:
    action = res.get("action", "")
    status = res.get("status", "")
    warnings = res.get("warnings") or []
    problem = status == "failed" or bool(warnings)
    route_tag = _route_label(res["route"]) if res.get("route") else ACTION_LABELS.get(action, action)
    model = f"<small>{_e(res['model'])}</small>" if res.get("model") else ""
    segs = ", ".join(res.get("segment_ids", []))
    warn_block = ""
    if warnings:
        items = "".join(f"<li>{_e(w)}</li>" for w in warnings)
        warn_block = f'<p><span class="tag warn">경고</span></p><ul class="warn">{items}</ul>'
    fail_block = '<p class="banner fail">정리에 실패했어요. 이 묶음은 다시 해 봐야 해요.</p>' if status == "failed" else ""
    return (
        f'<article class="card" data-row data-handoff="{int(action == REVIEW)}" data-problem="{int(problem)}">'
        f"<header><b>{_e(res.get('group_id'))}</b> <span class=\"tag\">{_e(route_tag)}</span>"
        f'<span class="state">{_e(STATUS_LABELS.get(status, status))}</span>{model}</header>'
        f'<p class="muted">{_clock(res.get("start"))} · 조각 {_e(segs)}</p>'
        f"{fail_block}{_output_html(res.get('output'))}{warn_block}</article>"
    )


def run_html(events: list[dict]) -> str:
    start = _last(events, "run_started") or {}
    lecture = start.get("lecture") or {}
    finished = _last(events, "run_finished")
    failed = _last(events, "run_failed")

    decisions: dict[str, dict] = {}
    outcomes: dict[str, dict] = {}
    results: dict[str, dict] = {}  # 같은 group_id는 나중 것이 이긴다
    for ev in events:
        kind = ev.get("type")
        if kind == "decision":
            decisions[ev["decision"]["segment_id"]] = ev["decision"]
        elif kind == "outcome":
            outcomes[ev["outcome"]["segment_id"]] = ev["outcome"]
        elif kind == "result":
            results[ev["result"]["group_id"]] = ev["result"]

    seg_result = {sid: res for res in results.values() for sid in res.get("segment_ids", [])}
    if failed:
        state = "실패"
    elif finished:
        state = "완료"
    else:
        state = "진행 중"

    seg_rows = []
    for seg in start.get("segments", []):
        sid = seg["id"]
        dec = decisions.get(sid, {})
        out = outcomes.get(sid)
        res = seg_result.get(sid, {})
        handed = bool(out) and out.get("action") == REVIEW
        problem = bool(dec.get("error")) or res.get("status") == "failed" or bool(res.get("warnings"))
        sent = "-"
        if out:
            sent = _route_label(out.get("route")) if out.get("action") == "HANDLE" else ACTION_LABELS.get(out["action"], out["action"])
        reason = HANDOFF_LABELS.get(out.get("handoff"), "-") if out and out.get("handoff") else "-"
        rechecked = ("예" if out.get("rechecked") else "아니오") if out else "-"
        cells = [
            _clock(seg.get("start")),
            seg.get("text", ""),
            sent,
            _ratio(dec.get("confidence")) if dec else "-",
            _ratio(dec.get("joke")) if dec else "-",
            _ratio(dec.get("unclear")) if dec else "-",
            dec.get("rule") or "-",
            reason,
            rechecked,
        ]
        cell_html = "".join(f"<td>{_e(c)}</td>" for c in cells)
        seg_rows.append(
            f'<tr data-row data-handoff="{int(handed)}" data-problem="{int(problem)}">{cell_html}</tr>'
        )

    counts: dict[str, int] = {}
    for res in results.values():
        key = res.get("route") or res.get("action", "")
        counts[key] = counts.get(key, 0) + 1
    count_html = "".join(_stat(n, ROUTE_LABELS.get(k, k)) for k, n in counts.items()) or '<p class="muted">아직 정리된 묶음이 없어요.</p>'

    meta = [
        ("라우터", start.get("router")),
        ("설정 판", start.get("config_version")),
        ("매뉴얼 판", start.get("manual_version")),
        ("걸린 시간", f"{float(finished['seconds']):.1f}초" if finished else "-"),
        ("라우팅만 확인", ("예" if start.get("route_only") else "아니오") if "route_only" in start else None),
        ("상태", state),
    ]
    meta_html = "".join(f"<div><dt>{_e(k)}</dt><dd>{_e(v if v is not None else '-')}</dd></div>" for k, v in meta)

    banners = ""
    if failed:
        banners += f'<p class="banner fail">{_e(failed.get("message", "실행이 멈췄어요."))}</p>'
    elif not finished:
        banners += '<p class="banner">아직 끝나지 않았어요. 기록된 것까지만 보여요.</p>'

    cards = [_card_html(res) for res in sorted(results.values(), key=lambda r: (r.get("start", 0), r.get("group_id", "")))]
    cards_html = '<div class="cards">' + "".join(cards) + "</div>" if cards else '<p class="muted">정리 결과가 아직 없어요.</p>'

    body = (
        f"<h1>{_e(lecture.get('title', '강의 정리 기록'))}</h1>"
        f'<dl class="meta">{meta_html}</dl>'
        f'<h2>범주별 묶음 수</h2><div class="stats">{count_html}</div>'
        f"{banners}"
        "<h2>조각</h2>"
        + _filters([("all", "전체"), ("handoff", "넘긴 것만"), ("problem", "실패·경고만")])
        + '<div class="wrap"><table class="wide"><thead><tr>'
        "<th>시각<th>글<th>보낸 곳<th>확신도<th>농담<th>뜻 모름<th>규칙<th>넘긴 이유<th>다시 읽음"
        "</tr></thead><tbody>" + "".join(seg_rows) + "</tbody></table></div>"
        "<h2>정리 결과</h2>"
        + _filters([("all", "전체"), ("handoff", "넘긴 것만"), ("problem", "실패·경고만")])
        + cards_html
    )
    return _page(lecture.get("title", "강의 정리 기록"), body)


# --- 평가 보고서 ---

def _confusion_html(confusion: dict[str, dict[str, int]]) -> str:
    cols: list[str] = []
    for gold, preds in confusion.items():
        for key in [gold, *preds]:
            if key not in cols:
                cols.append(key)
    head = "".join(f"<th>{_e(_route_label(c))}" for c in cols)
    body = []
    for gold in confusion:
        cells = []
        for col in cols:
            count = confusion[gold].get(col, 0)
            cls = ' class="diag"' if col == gold else ""
            cells.append(f"<td{cls}>{count}</td>")
        body.append(f"<tr><th>{_e(_route_label(gold))}" + "".join(cells) + "</tr>")
    return f'<div class="wrap"><table><thead><tr><th>정답 \\ 예측{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def _threshold_html(table: list[dict]) -> str:
    body = []
    for t in table:
        body.append(
            "<tr>"
            f"<td class='num'>{_e(_ratio(t.get('threshold')))}</td>"
            f"<td class='num'>{_e(t.get('review_caught'))}/{_e(t.get('review_total'))}</td>"
            f"<td class='num'>{_e(t.get('clear_sent_to_review'))}/{_e(t.get('clear_total'))}</td>"
            f"<td class='num'>{_e(t.get('auto_total'))}</td>"
            f"<td class='num'>{_e(_pct(t.get('auto_precision')))}</td>"
            "</tr>"
        )
    return (
        '<div class="wrap"><table><thead><tr><th>확신도 기준<th>검토 대기로 맞게 보냄'
        "<th>분명한 것을 잘못 보냄<th>자동 처리 수<th>자동 처리 정확도</tr></thead>"
        f"<tbody>{''.join(body)}</tbody></table></div>"
    )


def _label_table_html(per_label: dict[str, dict]) -> str:
    body = "".join(
        f"<tr><th>{_e(_route_label(k))}<td class='num'>{_e(_ratio(v['precision']))}"
        f"<td class='num'>{_e(_ratio(v['recall']))}<td class='num'>{_e(_ratio(v['f1']))}"
        f"<td class='num'>{_e(v['support'])}</tr>"
        for k, v in per_label.items()
    )
    return (
        '<div class="wrap"><table><thead><tr><th>범주<th>정확도(precision)<th>재현율(recall)<th>F1<th>정답 수</tr></thead>'
        f"<tbody>{body}</tbody></table></div>"
    )


def eval_html(rows: list[dict], summary: dict, previous: list[dict] | None = None) -> str:
    title = summary.get("title") or "평가 결과"
    prev_by_id = {r.get("id"): r for r in previous or []}

    stats = []
    cls = summary.get("classification")
    if cls:
        stats += [_stat(_pct(cls.get("accuracy")), "정확도"), _stat(_ratio(cls.get("macro_f1")), "macro F1"), _stat(cls.get("n", 0), "정답 있는 조각")]
    ho = summary.get("handoff")
    if ho:
        stats += [
            _stat(f"{ho.get('review_caught', 0)}/{ho.get('review_total', 0)}", "검토 대기로 맞게 보냄"),
            _stat(f"{ho.get('clear_sent_to_review', 0)}/{ho.get('clear_total', 0)}", "분명한 것을 잘못 보냄"),
            _stat(_pct(ho.get("auto_precision")), "자동 처리 정확도"),
        ]
    info = [("라우터", summary.get("router")), ("모델", summary.get("model")), ("지시문", summary.get("guide"))]
    info_html = "".join(f"<div><dt>{_e(k)}</dt><dd>{_e(v)}</dd></div>" for k, v in info if v)

    sections = [f"<h1>{_e(title)}</h1>"]
    if info_html:
        sections.append(f'<dl class="meta">{info_html}</dl>')
    if stats:
        sections.append('<h2>요약</h2><div class="stats">' + "".join(stats) + "</div>")
    if cls:
        sections.append("<h2>범주별 점수</h2>" + _label_table_html(cls.get("per_label", {})))
        sections.append("<h2>혼동 행렬</h2>" + _confusion_html(cls.get("confusion", {})))
    if summary.get("thresholds"):
        sections.append("<h2>확신도 기준별 넘기기</h2>" + _threshold_html(summary["thresholds"]))

    body_rows = []
    for row in rows:
        gold = row.get("gold_route")
        route = row.get("route")
        wrong = gold is not None and route != gold
        prev = prev_by_id.get(row.get("id"))
        changed = prev is not None and (prev.get("route") != route or prev.get("action") != row.get("action"))
        handed = row.get("action") == REVIEW
        gold_text = _route_label(gold) if gold is not None else ACTION_LABELS.get(row.get("gold_action"), "-")
        marks = ""
        if wrong:
            marks += '<span class="tag bad">틀림</span>'
        if changed:
            marks += f'<span class="tag changed">바뀜</span><small>이전 {_e(_route_label(prev.get("route")))}</small>'
        body_rows.append(
            f'<tr data-row data-wrong="{int(wrong)}" data-changed="{int(changed)}" data-handoff="{int(handed)}">'
            f"<td>{_e(row.get('id', ''))}</td>"
            f"<td>{_e(row.get('text', ''))}</td>"
            f"<td><small>앞: {_e(row.get('prev_text', ''))}</small><small>뒤: {_e(row.get('next_text', ''))}</small></td>"
            f"<td>{_e(gold_text)}</td>"
            f"<td>{marks}{_e(_route_label(route))}</td>"
            f"<td class='num'>{_e(_ratio(row.get('confidence')))}</td>"
            f"<td>{_e(ACTION_LABELS.get(row.get('action'), row.get('action', '-')))}</td>"
            f"<td>{_e(row.get('reason', ''))}</td>"
            "</tr>"
        )
    sections.append("<h2>조각별 결과</h2>")
    sections.append(_filters([("all", "전체"), ("wrong", "틀린 것만"), ("changed", "바뀐 것만"), ("handoff", "넘긴 것만")]))
    sections.append(
        '<div class="wrap"><table class="wide"><thead><tr><th>id<th>글<th>앞뒤<th>정답<th>예측<th>확신도<th>최종 처리<th>이유'
        f"</tr></thead><tbody>{''.join(body_rows)}</tbody></table></div>"
    )
    return _page(title, "".join(sections))
