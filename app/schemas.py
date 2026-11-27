from typing import Literal
from pydantic import BaseModel , field_validator , Field
from typing import Literal, get_args

Category = Literal["animal", "landscape", "object", "food", "other"]
SubjectKey = Literal["red fox", "wolf", "dog", "jackal" , "bear", "deer", "other"]

class ImageAnalysis(BaseModel):
    subject : str = Field(min_length=1,description="The primary subject, in plain words")
    subject_key: SubjectKey = Field(description="Closest match from the allowed list, or 'other'")
    category : Category = Field(description="General Category from the allowed list")
    attributes : list[str] = Field(min_length = 1, description="Visual attribute or tags")
    caption: str = Field(min_length=1, description="One-sentence description of the image")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence between 0.0 and 1.0")

    @field_validator("subject" , "subject_key", "category" , mode="before")
    @classmethod
    def clean_text(cls,v):
        return v.strip().lower() if isinstance(v,str) else v

    @field_validator("attributes")
    @classmethod
    def clean_attribute(cls , v:list[str])->list[str]:
        cleaned = [a.strip().lower() for a in v if a and a.strip()]
        if not cleaned:
            raise ValueError("attributes must contain at least one non-blank item")
        return cleaned

class PostIn(BaseModel):
    id: int
    title: str = Field(min_length=1)
    body: str = Field(min_length=1)
    

PostSubjectKey = Literal[(*get_args(SubjectKey), "unspecified")]

class PostSubject(BaseModel):
    subject_key: PostSubjectKey

    @field_validator("subject_key", mode="before")
    @classmethod
    def clean(cls, v):
        return v.strip().lower() if isinstance(v, str) else v

class ReviewIn(BaseModel):
    note: str | None = Field(default=None, max_length=500)

    @field_validator("note")
    @classmethod
    def clean_note(cls, v):
        if v is None:
            return None
        return v.strip() or None