"""
Query Router — classifies intent and generates Cypher templates.
All queries use WITH-clause label filtering (reliable through Python driver).
"""

import re

_SIMPLE_LOOKUP = re.compile(
    r"^(who is|tell me about|what is|show me|find|get)\s+(.+)$",
    re.IGNORECASE,
)

_LIST_ALL = re.compile(
    r"(list|show|get|what|give me).*(all|every)\s+"
    r"(people|persons|teams|projects|services|organizations|orgs|technologies|documents)",
    re.IGNORECASE,
)

_WHAT_EXISTS = re.compile(
    r"what\s+(people|persons|teams|projects|services|organizations|orgs|technologies|documents)\s+(exist|are there|do you have)",
    re.IGNORECASE,
)

_ASSOCIATION = re.compile(
    r"(what|which)\s+(organization|team|project|service|technology).*(is|are)\s+(.+?)\s+"
    r"(associated with|connected to|related to|part of|member of|in)",
    re.IGNORECASE,
)

_MULTI_HOP_KEYWORDS = [
    "affected", "impact", "depends", "dependency", "chain",
    "path", "route", "between", "through", "via",
    "if .* goes down", "if .* leaves", "blast radius",
]

_FILTER_WORDS = [" from ", " who work", " who are", " that work", " at ", " for "]

_LABEL_MAP = {
    "people": "Person",  "persons": "Person",  "person": "Person",
    "teams":  "Team",    "team":    "Team",
    "projects": "Project", "project": "Project",
    "services": "Service", "service": "Service",
    "organizations": "Organization", "orgs": "Organization", "org": "Organization",
    "technologies": "Technology", "technology": "Technology",
    "documents": "Document", "document": "Document",
}


class QueryRouter:

    def classify(self, question: str) -> dict:
        q = question.strip()

        if self._is_multi_hop(q):
            return {"intent": "multi_hop", "cypher": None, "params": {}, "entity": None}

        # "what X exist?"
        what_match = _WHAT_EXISTS.search(q)
        if what_match:
            raw   = what_match.group(1).lower()
            label = _LABEL_MAP.get(raw) or _LABEL_MAP.get(raw.rstrip("s")) or "Entity"
            return {
                "intent": "list_all",
                "cypher": (
                    f"MATCH (n:{label}) "
                    "WHERE n.name IS NOT NULL "
                    f"RETURN n.name AS name, '{label}' AS type "
                    "ORDER BY n.name LIMIT 50"
                ),
                "params": {},
                "entity": None,
            }

        # "list all X"
        list_match = _LIST_ALL.search(q)
        if list_match:
            if any(fw in q.lower() for fw in _FILTER_WORDS):
                return {"intent": "multi_hop", "cypher": None, "params": {}, "entity": None}
            raw   = list_match.group(3).lower()
            label = _LABEL_MAP.get(raw) or _LABEL_MAP.get(raw.rstrip("s")) or "Entity"
            return {
                "intent": "list_all",
                "cypher": (
                    f"MATCH (n:{label}) "
                    "WHERE n.name IS NOT NULL "
                    f"RETURN n.name AS name, '{label}' AS type "
                    "ORDER BY n.name LIMIT 50"
                ),
                "params": {},
                "entity": None,
            }

        # "what org is X associated with?"
        assoc_match = _ASSOCIATION.search(q)
        if assoc_match:
            entity_name = assoc_match.group(4).strip().strip("'\"")
            return {
                "intent": "simple_lookup",
                "cypher": (
                    "MATCH (e)-[r]->(n) "
                    "WHERE toLower(e.name) = toLower($name) "
                    "WITH e, r, n, [l IN labels(n) WHERE l <> 'Entity'] AS nspec "
                    "WHERE size(nspec) > 0 "
                    "RETURN DISTINCT nspec[0] AS type, n.name AS name, type(r) AS relationship "
                    "LIMIT 25"
                ),
                "params": {"name": entity_name},
                "entity": entity_name,
            }

        # "who is X?"
        simple_match = _SIMPLE_LOOKUP.match(q)
        if simple_match:
            entity_name = simple_match.group(2).strip().strip("'\"?.")
            if len(entity_name.split()) <= 4:
                return {
                    "intent": "simple_lookup",
                    "cypher": (
                        "MATCH (e) "
                        "WHERE toLower(e.name) = toLower($name) "
                        "WITH e, [l IN labels(e) WHERE l <> 'Entity'] AS espec "
                        "WHERE size(espec) > 0 "
                        "OPTIONAL MATCH (e)-[r]->(n) "
                        "WITH e, espec, "
                        "collect(DISTINCT {rel: type(r), target: n.name}) AS conns "
                        "RETURN e.name AS entity, espec[0] AS type, conns AS connections "
                        "LIMIT 1"
                    ),
                    "params": {"name": entity_name},
                    "entity": entity_name,
                }

        return {"intent": "multi_hop", "cypher": None, "params": {}, "entity": None}

    def _is_multi_hop(self, question: str) -> bool:
        q_lower = question.lower()
        return any(re.search(kw, q_lower) for kw in _MULTI_HOP_KEYWORDS)