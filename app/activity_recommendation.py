"""Explainable activity recommendation pipeline."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Protocol
from .db import get_db

CATEGORY_ALIASES = {
    "学习": {"学习", "自习", "阅读", "编程", "复习"},
    "运动": {"运动", "羽毛球", "篮球", "跑步", "徒步", "健身"},
    "兴趣": {"兴趣", "电影", "音乐", "摄影", "游戏", "桌游", "剧本杀", "推理"},
    "生活": {"生活", "美食", "旅行", "聊天", "交友"},
    "剧本杀": {"剧本杀", "桌游", "推理", "游戏"},
}

@dataclass
class ActivityContext:
    user_id: int
    include_conflicts: bool = False
    user: dict[str, Any] | None = None
    courses: list[dict[str, Any]] = field(default_factory=list)
    history: dict[str, int] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)

class ActivityFilter(Protocol):
    def apply(self, context: ActivityContext) -> ActivityContext: ...

def tags(value: str) -> set[str]:
    return {item.strip().lower() for item in value.split(",") if item.strip()}

def event_keywords(event: dict[str, Any]) -> set[str]:
    category = str(event["category"]).strip().lower()
    result = {category}
    result |= {item.lower() for item in CATEGORY_ALIASES.get(category, set())}
    text = f"{event['title']} {event.get('description', '')}".lower()
    for values in CATEGORY_ALIASES.values():
        result |= {item.lower() for item in values if item.lower() in text}
    return result

class LoadActivityDataFilter:
    def apply(self, context: ActivityContext) -> ActivityContext:
        db = get_db()
        row = db.execute("SELECT * FROM users WHERE id=?", (context.user_id,)).fetchone()
        context.user = dict(row) if row else None
        context.courses = [dict(r) for r in db.execute("SELECT * FROM courses WHERE user_id=?", (context.user_id,))]
        context.history = {r["category"].lower(): r["total"] for r in db.execute("SELECT e.category,COUNT(*) total FROM registrations r JOIN events e ON e.id=r.event_id WHERE r.user_id=? AND r.status='attended' GROUP BY e.category", (context.user_id,))}
        context.events = [dict(r) for r in db.execute("SELECT e.*,u.name creator_name,(SELECT COUNT(*) FROM registrations r WHERE r.event_id=e.id AND r.status IN ('registered','attended')) joined,(SELECT COUNT(*) FROM registrations r WHERE r.event_id=e.id AND r.user_id=? AND r.status IN ('registered','attended')) joined_by_me FROM events e JOIN users u ON u.id=e.creator_id WHERE e.status='active' ORDER BY e.event_date,e.start_time", (context.user_id,))]
        return context

class ScheduleConflictFilter:
    def apply(self, context: ActivityContext) -> ActivityContext:
        kept = []
        for event in context.events:
            weekday = date.fromisoformat(event["event_date"]).weekday() + 1
            conflicts = [course for course in context.courses if course["weekday"] == weekday and course["start_time"] < event["end_time"] and course["end_time"] > event["start_time"]]
            event["has_time_conflict"] = bool(conflicts)
            event["conflicting_courses"] = [{"id": c["id"], "course_name": c["course_name"], "start_time": c["start_time"], "end_time": c["end_time"]} for c in conflicts]
            event["time_score"] = 0.0 if conflicts else 1.0
            if context.include_conflicts or not conflicts: kept.append(event)
        context.events = kept; return context

class ActivityInterestFilter:
    def apply(self, context: ActivityContext) -> ActivityContext:
        interests = tags(context.user["interests"] if context.user else "")
        for event in context.events:
            common = sorted(interests & event_keywords(event))
            event["matched_interests"] = common
            event["interest_score"] = 1.0 if common else 0.0
        return context

class ParticipationHistoryFilter:
    def apply(self, context: ActivityContext) -> ActivityContext:
        maximum = max(context.history.values(), default=0)
        for event in context.events:
            count = context.history.get(str(event["category"]).lower(), 0)
            event["same_category_attended"] = count
            event["history_score"] = round(count / maximum, 3) if maximum else 0.0
        return context

class ActivityScoreFilter:
    def apply(self, context: ActivityContext) -> ActivityContext:
        for event in context.events:
            score = .4 * event["interest_score"] + .3 * event["time_score"] + .3 * event["history_score"]
            event["recommendation_score"] = round(score, 3)
            event["recommendation_percent"] = round(score * 100)
            reasons = []
            if event["matched_interests"]: reasons.append("符合你的兴趣：" + "、".join(event["matched_interests"][:3]))
            if event["same_category_attended"]: reasons.append(f"你已参加过 {event['same_category_attended']} 次同类活动")
            reasons.append("该时间段没有课程" if not event["has_time_conflict"] else "该时间段与课程冲突")
            event["recommendation_reason"] = "；".join(reasons)
        context.events.sort(key=lambda event: (-event["recommendation_score"], event["event_date"], event["start_time"], event["id"]))
        return context

class ActivityRecommendationPipeline:
    def __init__(self, filters: list[ActivityFilter] | None = None):
        self.filters = filters or [LoadActivityDataFilter(), ScheduleConflictFilter(), ActivityInterestFilter(), ParticipationHistoryFilter(), ActivityScoreFilter()]
    def run(self, user_id: int, include_conflicts: bool = False) -> list[dict[str, Any]]:
        context = ActivityContext(user_id, include_conflicts)
        for activity_filter in self.filters: context = activity_filter.apply(context)
        return context.events

def recommend_events(user_id: int, include_conflicts: bool = False) -> list[dict[str, Any]]:
    return ActivityRecommendationPipeline().run(user_id, include_conflicts)
