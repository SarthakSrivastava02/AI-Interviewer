from datetime import datetime
from typing import Optional, List
from sqlmodel import SQLModel, Field, Relationship

class InterviewSession(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    job_role: str
    experience_level: str  # Junior, Mid, Senior
    session_type: str      # Technical, Behavioral, HR, General
    resume_name: Optional[str] = None
    resume_text: Optional[str] = None
    
    # Aggregated metrics (populated upon completion)
    overall_score: Optional[float] = None
    technical_score: Optional[float] = None
    communication_score: Optional[float] = None
    grammar_score: Optional[float] = None
    completeness_score: Optional[float] = None
    general_feedback: Optional[str] = None

    # Relationships
    questions: List["InterviewQuestion"] = Relationship(back_populates="session", cascade_delete=True)
    responses: List["UserResponse"] = Relationship(back_populates="session", cascade_delete=True)
    report: Optional["PerformanceReport"] = Relationship(
        sa_relationship_kwargs={"uselist": False},
        back_populates="session",
        cascade_delete=True
    )

class InterviewQuestion(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    session_id: int = Field(foreign_key="interviewsession.id", ondelete="CASCADE")
    question_index: int  # 1-indexed
    question_text: str
    category: str        # Technical, Behavioral, HR
    expected_answer: Optional[str] = None

    # Relationships
    session: InterviewSession = Relationship(back_populates="questions")
    response: Optional["UserResponse"] = Relationship(back_populates="question", cascade_delete=True)

class UserResponse(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    session_id: int = Field(foreign_key="interviewsession.id", ondelete="CASCADE")
    question_id: int = Field(foreign_key="interviewquestion.id", ondelete="CASCADE")
    transcript: str
    duration_seconds: float
    speaking_speed_wpm: float
    
    # Detailed scoring
    score: float  # 0 to 100
    technical_score: float
    communication_score: float
    grammar_score: float
    completeness_score: float
    
    # Body language & emotional indicators
    expression_label: Optional[str] = None  # Smiling, Nervous, Confident, etc.
    expression_detail: Optional[str] = None  # Description of facial cues
    
    feedback: str
    grammar_corrections: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    session: InterviewSession = Relationship(back_populates="responses")
    question: InterviewQuestion = Relationship(back_populates="response")

class PrepStudyPlan(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    job_role: str
    experience_level: str
    timeline: str
    skill_gaps: Optional[str] = None       # Serialized JSON string
    study_schedule: Optional[str] = None   # Serialized JSON string
    recommendations: Optional[str] = None  # Serialized JSON string


class PerformanceReport(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    session_id: int = Field(foreign_key="interviewsession.id", ondelete="CASCADE")
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Overall Metrics
    overall_score: float
    grade: str
    readiness_score: float
    final_recommendation: str  # "Interview Ready", "Needs Improvement", "Requires Significant Practice"

    # Technical Sub-scores
    tech_knowledge_score: float
    problem_solving_score: float
    domain_knowledge_score: float

    # Communication Sub-scores
    speaking_clarity_score: float
    fluency_score: float
    speaking_pace_analysis: str
    vocabulary_quality: str
    filler_word_count: int

    # Face & Behavioral Sub-scores
    confidence_score: float
    eye_contact_score: float
    attention_score: float
    engagement_score: float
    professionalism_score: float

    # Qualitative Strengths
    technical_strengths: str
    communication_strengths: str
    behavioral_strengths: str

    # Qualitative Areas for Improvement
    weak_technical_areas: str
    communication_issues: str
    confidence_issues: str
    behavioral_issues: str

    # Recommendations
    learning_roadmap: str
    practice_suggestions: str
    improvement_tips: str
    recommended_resources: str

    # Interview Statistics
    total_duration_seconds: float
    questions_asked: int
    questions_answered: int
    average_response_time: float

    # Face Analytics
    average_eye_contact: float
    average_confidence: float
    attention_consistency: float
    multiple_face_violations: int
    violations_log: str  # JSON list of timestamps: ["12:03:11 PM", "12:07:52 PM"]

    # Voice Analytics
    average_speaking_speed: float
    confidence_trend: str  # JSON list of confidence scores over questions

    # Security Integrity Fields
    multiple_voice_violations: int = Field(default=0)
    device_violations: int = Field(default=0)
    integrity_score: float = Field(default=100.0)
    integrity_assessment: str = Field(default="PASS")  # "PASS" or "REVIEW REQUIRED"
    violations_details_log: str = Field(default="[]")  # JSON list of objects

    # Relationships
    session: InterviewSession = Relationship(back_populates="report")


