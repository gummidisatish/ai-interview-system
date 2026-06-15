from typing import Optional
from pydantic import BaseModel, EmailStr


class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str
    target_role: Optional[str] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class StartInterviewRequest(BaseModel):
    user_id: int
    role: str
    difficulty: str
    mode: str = "Technical"


class SubmitAnswerRequest(BaseModel):
    interview_id: int
    question_id: int
    user_answer: str


class SaveVideoAnalysisRequest(BaseModel):
    interview_id: int
    face_visible_score: float
    eye_contact_score: float
    stability_score: float
    video_score: float
    frames_analyzed: int
    face_missing_frames: int
    looking_away_frames: int
    status: str


class StartChatInterviewRequest(BaseModel):
    user_id: int
    course: str
    difficulty: str = "Mixed"


class ChatAnswerRequest(BaseModel):
    interview_id: int
    question_id: Optional[int] = None
    user_answer: str