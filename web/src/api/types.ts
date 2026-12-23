/**
 * 서버와 주고받는 모양.
 *
 * 하는 일
 * 1. src/cue_route/models.py와 같은 모양을 타입으로 적는다. 한쪽을 고치면 다른 쪽도 고친다.
 *
 * 근거: docs/11-api.md
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
export type Action = "HANDLE" | "REVIEW" | "OUT_OF_SCOPE";
export type HandoffReason = "low_confidence" | "unclear" | "refused" | "joke_task" | "router_error" | "unknown_route";

export interface Cue { t: number; text: string }
export interface Segment { id: string; start: number; end: number | null; text: string; lines: number }
export interface Lecture { id: string; course_id: string; order: number; title: string; video_id: string; uploaded_on: string | null }
export interface RouteConfig { name: string; label: string; description: string; handler: string; tools: string[]; guard_joke: boolean }

export interface Decision {
  segment_id: string; route: string | null; confidence: number; joke: number; unclear: number; refused: boolean;
  flagged: boolean; reason: string; rule: string | null; router: string; model: string | null; error: string | null;
}
export interface Outcome { segment_id: string; action: Action; route: string | null; handoff: HandoffReason | null; rechecked: boolean }

export interface ChecklistItem { task: string; due_text: string; due_date: string | null; status: "dated" | "past" | "no_deadline" | "needs_check" }
export interface ChecklistOutput { kind: "checklist"; items: ChecklistItem[] }
export interface QAOutput { kind: "qa_pairs"; pairs: { question: string; answer: string | null }[] }
export interface NoteOutput { kind: "concept_note"; title: string; body: string; formulas: string[]; analogy: string; exam_emphasis: boolean }
export type Output = ChecklistOutput | QAOutput | NoteOutput;

export interface Result {
  group_id: string; segment_ids: string[]; start: number; route: string | null; action: Action;
  status: "done" | "failed" | "skipped"; output: Output | null; warnings: string[]; tool_calls: string[];
  model: string | null; picked_by_human: boolean;
}

export type RunEvent =
  | { type: "run_started"; run_id: string; lecture: Lecture; cues: Cue[]; segments: Segment[]; routes: RouteConfig[];
      config_version: string; manual_version: string; router: string; route_only: boolean;
      threshold: number; unclear_threshold: number; joke_threshold: number }
  | { type: "decision"; decision: Decision }
  | { type: "outcome"; outcome: Outcome }
  | { type: "result"; result: Result }
  | { type: "run_finished"; seconds: number; counts: Record<string, number>; usage?: Record<string, Record<string, number>> }
  | { type: "run_failed"; message: string };

export interface EventPage { events: RunEvent[]; next: number; done: boolean }
export interface Meta { router: string; provider: string; model: string; route_only: boolean; routes: RouteConfig[]; threshold: number; unclear_threshold: number; joke_threshold: number }
export interface Demo { video_url: string; title: string; uploaded_on: string; transcript: string }
export interface RunRequest { video_url: string; title: string; uploaded_on: string | null; transcript: string }
export interface ApiError { code: string; message: string }

/** 지난 강의 한 줄. 새것부터 온다 */
export interface RunSummary {
  run_id: string; title: string; video_id: string; uploaded_on: string | null; started_at: string;
  status: "running" | "done" | "failed"; route_only: boolean; router: string; length: number; segments: number;
  counts: Record<string, number>; seconds: number | null;
}
export interface RunList { runs: RunSummary[] }
