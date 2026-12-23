/*
 * 무엇: 유튜브 페이지에 열려 있는 대본 창 읽기.
 * 하는 일: 영상 번호, 제목, 올린 날, 대본 줄(초, 글)을 돌려준다. 읽기만 한다.
 * 근거: docs/13-transcript-extractor.md, D-0021
 * 이력: 2026-12-23  eple-lab (Claude)  처음 작성
 */

// 페이지 안에 통째로 넣어 실행하므로 바깥의 변수나 함수를 쓰지 않는다.
function readYouTube() {
  const onYouTube = /(^|\.)youtube\.com$/.test(location.hostname);
  const path = location.pathname.match(/^\/(?:live|shorts)\/([\w-]{11})\/?$/);
  const query = location.pathname === "/watch" ? new URLSearchParams(location.search).get("v") : null;
  const found = path ? path[1] : query;
  const videoId = onYouTube && /^[\w-]{11}$/.test(found || "") ? found : null;

  // 화면에는 안 보이지만 시각 옆에 붙는 읽기용 글. 예: "1 minute, 4 seconds", "1분 4초"
  const labels = (t) => {
    const values = [
      [Math.floor(t / 3600), "hour", "시간"],
      [Math.floor((t % 3600) / 60), "minute", "분"],
      [t % 60, "second", "초"],
    ];
    const nonzero = values.filter((v) => v[0]);
    const used = nonzero.length ? nonzero : values.slice(-1);
    return [
      used.map(([n, word]) => `${n} ${word}${n === 1 ? "" : "s"}`).join(", "),
      used.map(([n, , word]) => `${n}${word}`).join(" "),
    ];
  };

  const visible = (el) =>
    el.getClientRects().length > 0 || [...el.querySelectorAll("*")].some((c) => c.getClientRects().length > 0);

  const lines = [];
  let panel = false;
  for (const el of document.querySelectorAll("ytd-transcript-segment-renderer, transcript-segment-view-model")) {
    // 다음 영상으로 넘어가도 옛 대본 창이 숨은 채 남을 수 있다.
    if (!visible(el)) continue;
    panel = true;
    const walker = document.createTreeWalker(el, 4 /* 글 노드만 */);
    const texts = [];
    while (walker.nextNode()) {
      const text = walker.currentNode.nodeValue.replace(/\s+/g, " ").trim();
      if (text) texts.push(text);
    }
    const time = (texts[0] || "").match(/^(?:(\d+):)?(\d{1,3}):(\d{2})$/);
    if (!time) continue;
    const seconds = Number(time[1] || 0) * 3600 + Number(time[2]) * 60 + Number(time[3]);
    const rest = texts.slice(1);
    if (labels(seconds).includes(rest[0])) rest.shift();
    if (rest.length) lines.push([seconds, rest.join(" ")]);
  }

  // 플레이어 정보의 모양은 확인하지 못했다. 없거나 다르면 조용히 넘어간다.
  let title = null;
  let uploadedOn = null;
  try {
    const response = document.querySelector("#movie_player")?.getPlayerResponse?.();
    if (videoId && response?.videoDetails?.videoId === videoId) {
      const name = response.videoDetails.title;
      const date = response.microformat?.playerMicroformatRenderer?.publishDate;
      if (typeof name === "string") title = name;
      if (typeof date === "string") uploadedOn = date.slice(0, 10);
    }
  } catch {
    // 제목은 아래에서 문서 제목으로 대신한다.
  }
  if (!title) title = document.title.replace(/^\(\d+\+?\)\s*/, "").replace(/ - YouTube$/, "");

  return { video_id: videoId, title, uploaded_on: uploadedOn, lines, panel };
}
