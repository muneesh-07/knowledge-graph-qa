"""
Pydantic schemas — with Graph Schema Enforcement.
All entity types and relation types are validated and snapped to allowed values.
Duplicate entities and self-loop relationships are auto-removed.
"""

from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Optional


# ── Allowed Types ─────────────────────────────────────────────────────────────

ENTITY_TYPES = ["Person", "Team", "Project", "Service", "Technology", "Document", "Role", "Organization"]

RELATION_TYPES = [
    "WORKS_ON",    # Person -> Project
    "MEMBER_OF",   # Person -> Team
    "MANAGES",     # Person -> Person
    "OWNS",        # Team   -> Service
    "DEPENDS_ON",  # Project -> Service
    "AUTHORED",    # Person -> Document
    "USES",        # Project -> Technology
    "REPORTS_TO",  # Person -> Person
    "LEADS",       # Person -> Team or Project
    "PART_OF",     # Team   -> Organization
    "HOLDS_ROLE",  # Person -> Role
    "RELATED_TO",  # Generic fallback
]

_ENTITY_SET   = set(ENTITY_TYPES)
_RELATION_SET = set(RELATION_TYPES)

# Common LLM mis-label corrections
_ENTITY_FALLBACK = {
    # Company / org variants
    "Company":     "Organization", "Corp":        "Organization",
    "Firm":        "Organization", "Institution": "Organization",
    "University":  "Organization", "School":      "Organization",
    "Government":  "Organization", "Agency":      "Organization",
    "Association": "Organization", "Foundation":  "Organization",
    "Party":       "Organization", "Union":       "Organization",
    # Location variants — mistral uses these, map to Organization as closest
    "Location":    "Organization", "Country":     "Organization",
    "City":        "Organization", "Place":       "Organization",
    "Region":      "Organization", "State":       "Organization",
    "Province":    "Organization", "Territory":   "Organization",
    "Loc":         "Organization",
    # Project variants
    "Product":     "Project",      "Initiative":  "Project",
    "Programme":   "Project",      "Program":     "Project",
    # Technology variants
    "Tool":        "Technology",   "Library":     "Technology",
    "Framework":   "Technology",   "Platform":    "Technology",
    "Language":    "Technology",   "Software":    "Technology",
    # Person variants
    "Employee":    "Person",       "Staff":       "Person",
    "Worker":      "Person",       "Individual":  "Person",
    "Artist":      "Person",       "Politician":  "Person",
    "Athlete":     "Person",       "Painter":     "Person",
    # Team variants
    "Group":       "Team",         "Department":  "Team",
    "Division":    "Team",         "Committee":   "Team",
    "Band":        "Team",         "Crew":        "Team",
}

_RELATION_FALLBACK = {
    # ── llama3.2 natural-language variants (confirmed from test output) ──
    "TEAM_LEAD":          "LEADS",
    "TEAM_LEADER":        "LEADS",
    "TECH_LEAD":          "LEADS",
    "LEAD":               "LEADS",
    "LEADER":             "LEADS",
    "MANAGER":            "MANAGES",
    "MANAGED_BY":         "MANAGES",
    "MANAGEMENT":         "MANAGES",
    "SUPERVISES":         "MANAGES",
    "SUPERVISED_BY":      "MANAGES",
    "MEMBER":             "MEMBER_OF",
    "MEMBER_OF_TEAM":     "MEMBER_OF",
    "TEAM_MEMBER":        "MEMBER_OF",
    "BELONGS_TO":         "MEMBER_OF",
    "PART_OF_TEAM":       "MEMBER_OF",
    "WORKS_WITH":         "WORKS_ON",
    "WORKING_ON":         "WORKS_ON",
    "CONTRIBUTOR":        "WORKS_ON",
    "CONTRIBUTES_TO":     "WORKS_ON",
    "ASSIGNED_TO":        "WORKS_ON",
    "INVOLVED_IN":        "WORKS_ON",
    "EMPLOYEE_OF":        "MEMBER_OF",
    "EMPLOYMENT":         "MEMBER_OF",
    "HIRED_BY":           "MEMBER_OF",
    "OWNS_SERVICE":       "OWNS",
    "OWNED_BY":           "OWNS",
    "RESPONSIBLE_FOR":    "OWNS",
    "MAINTAINS":          "OWNS",
    "DEPENDS":            "DEPENDS_ON",
    "DEPENDENCY":         "DEPENDS_ON",
    "REQUIRES":           "DEPENDS_ON",
    "DEPENDENT_ON":       "DEPENDS_ON",
    "WROTE":              "AUTHORED",
    "WRITTEN_BY":         "AUTHORED",
    "AUTHOR":             "AUTHORED",
    "AUTHOR_OF":          "AUTHORED",
    "CREATED":            "AUTHORED",
    "CREATED_BY":         "AUTHORED",
    "UTILIZES":           "USES",
    "USING":              "USES",
    "BUILT_WITH":         "USES",
    "POWERED_BY":         "USES",
    "IMPLEMENTED_WITH":   "USES",
    "REPORTS":            "REPORTS_TO",
    "REPORTS_TO_MANAGER": "REPORTS_TO",
    "DIRECT_REPORT":      "REPORTS_TO",
    "HEADING":            "LEADS",
    "HEADS":              "LEADS",
    "HEAD_OF":            "LEADS",
    "DIRECTOR_OF":        "LEADS",
    "LEADING":            "LEADS",
    "PART_OF_ORG":        "PART_OF",
    "PART_OF_ORGANIZATION": "PART_OF",
    "SUBSIDIARY_OF":      "PART_OF",
    "DIVISION_OF":        "PART_OF",
    "ROLE":               "HOLDS_ROLE",
    "HAS_ROLE":           "HOLDS_ROLE",
    "TITLE":              "HOLDS_ROLE",
    "HAS_TITLE":          "HOLDS_ROLE",
    "POSITION":           "HOLDS_ROLE",
    "ASSOCIATED_WITH":    "RELATED_TO",
    "CONNECTED_TO":       "RELATED_TO",
    "LINKED_TO":          "RELATED_TO",
    "COLLABORATES_WITH":  "RELATED_TO",
}


class ExtractedEntity(BaseModel):
    name: str = Field(description="The exact name of the entity as mentioned in the text")
    type: str = Field(description=f"Entity type — one of: {', '.join(ENTITY_TYPES)}")
    description: Optional[str] = Field(default=None, description="Brief description if available")

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Entity name cannot be empty")
        return v

    @field_validator("type")
    @classmethod
    def enforce_entity_type(cls, v: str) -> str:
        """Snap unknown types to closest valid type; never crash."""
        normalised = v.strip().title()
        if normalised in _ENTITY_SET:
            return normalised
        return _ENTITY_FALLBACK.get(normalised, "Organization")


class ExtractedRelationship(BaseModel):
    source: str = Field(description="Name of the source entity")
    target: str = Field(description="Name of the target entity")
    type: str = Field(description=f"Relationship type — one of: {', '.join(RELATION_TYPES)}")
    properties: Optional[dict] = Field(default=None, description="Optional extra properties")

    @field_validator("type")
    @classmethod
    def enforce_relation_type(cls, v: str) -> str:
        """Normalise relation type; default to RELATED_TO if unknown."""
        normalised = v.strip().upper().replace(" ", "_").replace("-", "_")
        if normalised in _RELATION_SET:
            return normalised
        return _RELATION_FALLBACK.get(normalised, "RELATED_TO")

    @field_validator("source", "target")
    @classmethod
    def endpoints_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Relationship source/target cannot be empty")
        return v

    @model_validator(mode="after")
    def source_target_differ(self) -> "ExtractedRelationship":
        if self.source.lower() == self.target.lower():
            raise ValueError(f"Self-loop not allowed: '{self.source}' -> '{self.target}'")
        return self


class ExtractionResult(BaseModel):
    """
    Structured output per chunk — validated, deduplicated, schema-enforced.
    """
    entities: list[ExtractedEntity] = Field(default_factory=list)
    relationships: list[ExtractedRelationship] = Field(default_factory=list)

    @model_validator(mode="after")
    def deduplicate(self) -> "ExtractionResult":
        """Remove duplicate entities and relationships in-place."""
        seen: set[tuple] = set()
        unique_e = []
        for e in self.entities:
            key = (e.name.lower(), e.type)
            if key not in seen:
                seen.add(key)
                unique_e.append(e)
        self.entities = unique_e

        seen_r: set[tuple] = set()
        unique_r = []
        for r in self.relationships:
            key = (r.source.lower(), r.target.lower(), r.type)
            if key not in seen_r:
                seen_r.add(key)
                unique_r.append(r)
        self.relationships = unique_r
        return self