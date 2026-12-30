"""Import every model so Base.metadata (and Alembic) can see them."""
from app.models.college import Campus, College
from app.models.community import Answer, HelpfulVote, Notification, Question, Report, SearchLog
from app.models.company import Company, CompanyFollow, RoadmapRevision, StoryCompany
from app.models.learn import LearnCard, Quiz, QuizAttempt
from app.models.news import JobRun, RawItem, Source, Story, StoryItem, StoryTranslation, TelegramSubscriber
from app.models.user import DigestLog, Interest, OtpCode, User, UserProfile, VerificationRequest

__all__ = [
    "College", "Campus", "Source", "RawItem", "Story", "StoryItem", "TelegramSubscriber", "JobRun",
    "User", "UserProfile", "Interest", "OtpCode", "VerificationRequest", "DigestLog",
    "LearnCard", "Quiz", "QuizAttempt",
    "Company", "CompanyFollow", "StoryCompany", "RoadmapRevision",
    "Question", "Answer", "HelpfulVote", "Report", "Notification", "SearchLog", "StoryTranslation",
]
