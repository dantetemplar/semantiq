from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class Issue(BaseModel):
    criterion: str = Field(description="Название критерия из списка проблем")
    citation: str = Field(description="Цитата из текста, содержащая проблему")
    explanation: str = Field(description="Объяснение, почему это является проблемой")
    recommendation: str = Field(
        description="Рекомендация по исправлению, если нет рекомендаций по исправлению, то отправь пустую строку."
    )
    corrected_text: str = Field(
        description="Исправленный вариант текста, который можно скопировать и использовать (должен отличаться от citation), если нет рекомендаций по исправлению, то отправь пустую строку."
    )


class CriteriaSet(BaseModel):
    id: str
    name: str
    timestamp: datetime
    file_id: str
    filename: str
    previous_response_id: str | None = None
    response_text: str | None = None


class Check(BaseModel):
    model_config = ConfigDict(revalidate_instances="never")

    id: str
    name: str
    timestamp: datetime
    document_text: str
    issues: list[Issue]
    document_name: str
    review: str | None = None
    criteria_id: str | None = None
    accept: bool | None = None
