"""Bounded internal context and public, final-answer-only conversation output."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.schemas.conversation import ConversationAgentChatRequest
from app.schemas.evidence import ContractEvidence
from app.agent_core.schemas import LegalCitation


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid')


class RecentTurn(StrictModel):
    role: Literal['USER', 'ASSISTANT']
    content: str = Field(min_length=1, max_length=2000)


class Discussion(StrictModel):
    finding_id: str = Field(min_length=1, max_length=100)
    finding_index: int = Field(ge=0, le=9999)
    clause: str = Field(min_length=1, max_length=500)
    risk: str = Field(max_length=1200)
    risk_category: str = Field(max_length=100)
    severity: str = Field(max_length=32)
    # Locators are restored from the owned report; never accepted from the browser.
    evidence: list[ContractEvidence] = Field(default_factory=list, max_length=8)


class FollowUpContext(StrictModel):
    recent_turns: list[RecentTurn] = Field(default_factory=list, max_length=6)
    discussion: Discussion | None = None

    @model_validator(mode='after')
    def bounded_text(self):
        if sum(len(t.content) for t in self.recent_turns) > 8000:
            raise ValueError('Recent context exceeds budget')
        if self.discussion and any(len(e.quote) > 4000 for e in self.discussion.evidence):
            raise ValueError('Locator text exceeds budget')
        return self


class FollowUpRequest(ConversationAgentChatRequest):
    follow_up: FollowUpContext


class AnswerDraft(StrictModel):
    answer: str = Field(min_length=1, max_length=6000)
    kind: Literal['explanation', 'revision_example', 'insufficient']
    contract_reference_ids: list[str] = Field(default_factory=list, max_length=6)
    legal_citation_ids: list[str] = Field(default_factory=list, max_length=5)


class ContractReference(ContractEvidence):
    evidence_id: str
    clause: str = ''
    verification_status: None = None


class FollowUpAnswer(StrictModel):
    response_type: Literal['follow_up_answer'] = 'follow_up_answer'
    answer: str = Field(min_length=1, max_length=6400)
    related_finding_id: str | None = None
    discussion: Discussion | None = None
    contract_references: list[ContractReference] = Field(default_factory=list, max_length=6)
    legal_citations: list[LegalCitation] = Field(default_factory=list, max_length=5)
    status: Literal['COMPLETED'] = 'COMPLETED'
