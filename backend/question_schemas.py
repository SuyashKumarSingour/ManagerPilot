from pydantic import BaseModel, Field


class ClarificationQuestion(BaseModel):
    question: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class QuestionLists(BaseModel):
    em_questions: list[ClarificationQuestion]
    client_questions: list[ClarificationQuestion]