"""Group related items (e.g. three papers on the same idea) for the digest.

Two items join a group when the LLM gave them the same theme label, or their
titles+summaries overlap strongly. Union-find keeps it transitive.
"""

from __future__ import annotations

import re

from edwatch.models import ScoredItem

_WORD = re.compile(r"[a-z][a-z0-9\-]{2,}")
_STOP = set("the and for with from that this into using based their about via over under towards toward "
            "study paper new learning students student model models large language llm llms education "
            "educational using approach".split())


def _bag(s: ScoredItem) -> set[str]:
    text = f"{s.item.title} {s.assessment.summary}".lower()
    return {w for w in _WORD.findall(text) if w not in _STOP}


def group_items(items: list[ScoredItem], threshold: float = 0.28) -> list[list[ScoredItem]]:
    parent = list(range(len(items)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    bags = [_bag(s) for s in items]
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            same_theme = items[i].assessment.theme == items[j].assessment.theme
            inter = len(bags[i] & bags[j])
            jac = inter / max(1, len(bags[i] | bags[j]))
            if same_theme or (jac >= threshold and inter >= 4):
                parent[find(i)] = find(j)

    groups: dict[int, list[ScoredItem]] = {}
    for i, s in enumerate(items):
        groups.setdefault(find(i), []).append(s)
    out = sorted(groups.values(), key=lambda g: max(x.score for x in g), reverse=True)
    for gid, g in enumerate(out):
        for s in g:
            s.group_id = gid if len(g) > 1 else None
    return out
