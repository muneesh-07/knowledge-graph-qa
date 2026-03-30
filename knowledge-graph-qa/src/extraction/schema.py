"""
Pydantic schemas for all extracted entities and relationships.
These are the core data models the LLM will populate via structured outputs.
"""

from pydantic import BaseModel, Field
from typing import Optional


# ── Entity Types ──────────────────────────────────────────────────────────────

ENTITY_TYPES = ["Person", "Team", "Project", "Service", "Technology", "Document", "Role", "Organization"]

RELATION_TYPES = [
    "WORKS_ON",       # Person -> Project
    "MEMBER_OF",      # Person -> Team
    "MANAGES",        # Person -> Person
    "OWNS",           # Team   -> Service
    "DEPENDS_ON",     # Project -> Service
    "AUTHORED",       # Person -> Document
    "USES",           # Project -> Technology
    "REPORTS_TO",     # Person -> Person
    "LEADS",          # Person -> Team or Project
    "PART_OF",        # Team -> Organization
    "HOLDS_ROLE",     # Person -> Role
    "RELATED_TO",     # Generic fallback
]


class ExtractedEntity(BaseModel):
    name: str = Field(description="The exact name of the entity as mentioned in the text")
    type: str = Field(description=f"Entity type — one of: {', '.join(ENTITY_TYPES)}")
    description: Optional[str] = Field(default=None, description="Brief description if available")


class ExtractedRelationship(BaseModel):
    source: str = Field(description="Name of the source entity")
    target: str = Field(description="Name of the target entity")
    type: str = Field(description=f"Relationship type — one of: {', '.join(RELATION_TYPES)}")
    properties: Optional[dict] = Field(default=None, description="Optional extra properties like role, since, etc.")


class ExtractionResult(BaseModel):
    """
    The structured output the LLM fills in for each document chunk.
    Both entities and relationships are validated against Pydantic schemas.
    """
    entities: list[ExtractedEntity] = Field(
        default_factory=list,
        description="All entities found in the text"
    )
    relationships: list[ExtractedRelationship] = Field(
        default_factory=list,
        description="All relationships found between entities in the text"
    )
