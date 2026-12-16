from pydantic import BaseModel, ConfigDict, Field, field_validator


class ClarificationQuestion(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=600)
    reason: str = Field(min_length=1, max_length=600)


class QuestionLists(BaseModel):
    em_questions: list[ClarificationQuestion] = Field(default_factory=list, max_length=10)
    client_questions: list[ClarificationQuestion] = Field(default_factory=list, max_length=15)

    @field_validator("em_questions", "client_questions")
    @classmethod
    def drop_blank_questions(cls, value: list[ClarificationQuestion]) -> list[ClarificationQuestion]:
        return [item for item in value if item.question.strip()]


class RequirementsSummary(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    summary: str = Field(min_length=1, max_length=4000)
    decisions: list[str] = Field(default_factory=list, max_length=40)
    open_items: list[str] = Field(default_factory=list, max_length=40)
    assumptions: list[str] = Field(default_factory=list, max_length=40)

    @field_validator("decisions", "open_items", "assumptions")
    @classmethod
    def drop_blank_items(cls, value: list[str]) -> list[str]:
        return [item.strip() for item in value if item.strip()]
