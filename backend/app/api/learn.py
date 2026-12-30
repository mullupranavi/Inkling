"""Learn mode: GET /stories/{id}/learn, GET /quiz/current, POST /quiz/{id}/attempt."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.db import get_db
from app.core.security import current_user, optional_user
from app.models import Quiz, QuizAttempt, RawItem, Story, User
from app.services.learn import ensure_learn_cards
from app.services.quiz import get_or_create_quiz

router = APIRouter(tags=["learn"])

Level = Literal["beginner", "intermediate", "advanced"]


class LearnCardOut(BaseModel):
    story_id: int
    level: Level
    concept: str
    explanation: str
    resource_title: str
    resource_url: str
    resource_type: str
    task: str
    task_minutes: int
    interview_points: list[str]
    generic: bool  # True for topic-level offline cards (no AI key configured)


@router.get("/stories/{story_id}/learn", response_model=LearnCardOut)
def learn_card(story_id: int, level: Level = Query("beginner"), db: Session = Depends(get_db)):
    story = db.scalar(select(Story).where(Story.id == story_id, Story.summary.is_not(None))
                      .options(selectinload(Story.items).selectinload(RawItem.source)))
    if not story:
        raise HTTPException(404, "Story not found")
    card = next(c for c in ensure_learn_cards(db, story) if c.level == level)
    return LearnCardOut(story_id=story.id, level=card.level, concept=card.concept, explanation=card.explanation,
                        resource_title=card.resource_title, resource_url=card.resource_url,
                        resource_type=card.resource_type, task=card.task, task_minutes=card.task_minutes,
                        interview_points=card.interview_points, generic=card.model == "offline")


# --- Weekly quiz ----------------------------------------------------------------------------

class QuestionOut(BaseModel):
    story_id: int
    story_title: str | None
    question: str
    options: list[str]


class ResultOut(BaseModel):
    your_answer: int | None
    correct_index: int
    correct: bool
    explanation: str


class AttemptOut(BaseModel):
    score: int
    total: int
    results: list[ResultOut]


class QuizOut(BaseModel):
    id: int
    week: str
    questions: list[QuestionOut]
    attempt: AttemptOut | None  # present once the user has answered
    participants: int


class AttemptIn(BaseModel):
    answers: list[int | None] = Field(min_length=1, max_length=10)


def _results(quiz: Quiz, answers: list[int | None]) -> AttemptOut:
    results = []
    for i, q in enumerate(quiz.questions_json):
        mine = answers[i] if i < len(answers) else None
        results.append(ResultOut(your_answer=mine, correct_index=q["answer_index"], correct=mine == q["answer_index"],
                                 explanation=q["explanation"]))
    return AttemptOut(score=sum(r.correct for r in results), total=len(results), results=results)


@router.get("/quiz/current", response_model=QuizOut)
def current_quiz(user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    quiz = get_or_create_quiz(db)
    if not quiz:
        raise HTTPException(404, "This week's quiz needs at least 5 stories. Check back after the next news update.")
    titles = dict(db.execute(select(Story.id, Story.title).where(
        Story.id.in_([q["story_id"] for q in quiz.questions_json]))).all())
    attempt = db.scalar(select(QuizAttempt).where(QuizAttempt.user_id == user.id, QuizAttempt.quiz_id == quiz.id)) \
        if user else None
    return QuizOut(
        id=quiz.id, week=quiz.week,
        questions=[QuestionOut(story_id=q["story_id"], story_title=titles.get(q["story_id"]), question=q["question"],
                               options=q["options"]) for q in quiz.questions_json],
        attempt=_results(quiz, attempt.answers) if attempt else None,
        participants=db.scalar(select(func.count(QuizAttempt.id)).where(QuizAttempt.quiz_id == quiz.id)) or 0,
    )


@router.post("/quiz/{quiz_id}/attempt", response_model=AttemptOut)
def attempt_quiz(quiz_id: int, body: AttemptIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(404, "Quiz not found")
    if len(body.answers) != len(quiz.questions_json):
        raise HTTPException(422, f"Answer all {len(quiz.questions_json)} questions.")
    if any(a is not None and not 0 <= a <= 3 for a in body.answers):
        raise HTTPException(422, "Each answer must be 0-3.")
    if db.scalar(select(QuizAttempt.id).where(QuizAttempt.user_id == user.id, QuizAttempt.quiz_id == quiz.id)):
        raise HTTPException(409, "You've already taken this week's quiz.")
    out = _results(quiz, body.answers)
    db.add(QuizAttempt(user_id=user.id, quiz_id=quiz.id, answers=body.answers, score=out.score))
    db.commit()
    return out
