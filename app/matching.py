"""Composable pipeline for CampusMate's explainable user matching."""
from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Protocol
from .db import get_db

DAY_START, DAY_END = 8 * 60, 22 * 60
WEEK_MINUTES = 7 * (DAY_END - DAY_START)

def to_minutes(value: str) -> int:
    hour, minute = map(int, value.split(":")); return hour * 60 + minute

def format_time(value: int) -> str:
    return f"{value // 60:02d}:{value % 60:02d}"

def free_intervals(courses: list[dict[str, Any]], weekday: int) -> list[tuple[int, int]]:
    """Return normalized free intervals, clipping and merging busy periods."""
    busy = sorted((max(DAY_START, to_minutes(c["start_time"])), min(DAY_END, to_minutes(c["end_time"]))) for c in courses if c["weekday"] == weekday and to_minutes(c["end_time"]) > DAY_START and to_minutes(c["start_time"]) < DAY_END)
    merged: list[list[int]] = []
    for start, end in busy:
        if start >= end: continue
        if merged and start <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], end)
        else: merged.append([start, end])
    result, cursor = [], DAY_START
    for start, end in merged:
        if start > cursor: result.append((cursor, start))
        cursor = max(cursor, end)
    if cursor < DAY_END: result.append((cursor, DAY_END))
    return result

def interval_intersections(left: list[tuple[int, int]], right: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Intersect two sorted interval lists in linear time."""
    result, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        start, end = max(left[i][0], right[j][0]), min(left[i][1], right[j][1])
        if start < end: result.append((start, end))
        if left[i][1] <= right[j][1]: i += 1
        else: j += 1
    return result

def parse_interests(value: str) -> set[str]:
    return {tag.strip().lower() for tag in value.split(",") if tag.strip()}

@dataclass
class MatchContext:
    user_id: int
    threshold: int
    users: list[dict[str, Any]] = field(default_factory=list)
    courses: dict[int, list[dict[str, Any]]] = field(default_factory=dict)
    candidates: list[dict[str, Any]] = field(default_factory=list)

class MatchFilter(Protocol):
    def apply(self, context: MatchContext) -> MatchContext: ...

class LoadDataFilter:
    """Bulk-load in two queries, avoiding the previous N+1 query pattern."""
    def apply(self, context: MatchContext) -> MatchContext:
        # Only select public matching fields; never expose password hashes or private profiles.
        db = get_db(); context.users = [dict(r) for r in db.execute("SELECT id,name,major,interests,account FROM users ORDER BY id")]
        grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for row in db.execute("SELECT * FROM courses ORDER BY user_id,weekday,start_time,end_time"):
            item = dict(row); grouped[item["user_id"]].append(item)
        context.courses = dict(grouped); return context

class CandidateFilter:
    def apply(self, context: MatchContext) -> MatchContext:
        current = next((u for u in context.users if u["id"] == context.user_id), None)
        if current is None: context.candidates = []; return context
        my_tags = parse_interests(current["interests"])
        context.candidates = [{**u, "_my_tags": my_tags, "_tags": parse_interests(u["interests"])} for u in context.users if u["id"] != context.user_id]
        return context

class AvailabilityFilter:
    def apply(self, context: MatchContext) -> MatchContext:
        mine, accepted = context.courses.get(context.user_id, []), []
        for candidate in context.candidates:
            other, slots, total = context.courses.get(candidate["id"], []), [], 0
            for weekday in range(1, 8):
                overlaps = interval_intersections(free_intervals(mine, weekday), free_intervals(other, weekday))
                minutes = sum(end - start for start, end in overlaps); total += minutes
                if minutes: slots.append({"weekday": weekday, "overlap_minutes": minutes, "intervals": [{"start_time": format_time(start), "end_time": format_time(end)} for start, end in overlaps]})
            if total >= context.threshold:
                candidate.update(common_minutes=total, common_hours=round(total / 60, 1), common_slots=slots, time_score=round(min(total / WEEK_MINUTES, 1), 3)); accepted.append(candidate)
        context.candidates = accepted; return context

class InterestFilter:
    def apply(self, context: MatchContext) -> MatchContext:
        for candidate in context.candidates:
            mine, theirs = candidate["_my_tags"], candidate["_tags"]; union = mine | theirs; common = sorted(mine & theirs)
            candidate["interest_score"] = round(len(common) / len(union), 3) if union else 0.0; candidate["common_interests"] = common
        return context

class ScoreFilter:
    def __init__(self, time_weight: float = .7, interest_weight: float = .3):
        if round(time_weight + interest_weight, 10) != 1: raise ValueError("matching weights must sum to 1")
        self.time_weight, self.interest_weight = time_weight, interest_weight
    def apply(self, context: MatchContext) -> MatchContext:
        for candidate in context.candidates:
            candidate["total_score"] = round(self.time_weight * candidate["time_score"] + self.interest_weight * candidate["interest_score"], 3)
            reasons = (["共同兴趣：" + "、".join(candidate["common_interests"][:3])] if candidate["common_interests"] else []) + [f"每周共同空闲 {candidate['common_hours']} 小时"]
            candidate["match_reason"] = "；".join(reasons)
        return context

class PresentFilter:
    def apply(self, context: MatchContext) -> MatchContext:
        context.candidates.sort(key=lambda item: (-item["total_score"], item["id"]))
        for candidate in context.candidates:
            candidate["interests"] = sorted(candidate.pop("_tags")); candidate.pop("_my_tags", None)
        return context

class MatchingPipeline:
    def __init__(self, filters: list[MatchFilter] | None = None):
        self.filters = filters or [LoadDataFilter(), CandidateFilter(), AvailabilityFilter(), InterestFilter(), ScoreFilter(), PresentFilter()]
    def run(self, user_id: int = 1, threshold: int = 60) -> list[dict[str, Any]]:
        context = MatchContext(user_id, threshold)
        for match_filter in self.filters: context = match_filter.apply(context)
        return context.candidates

def match_users(uid: int = 1, threshold: int = 60) -> list[dict[str, Any]]:
    return MatchingPipeline().run(uid, threshold)
