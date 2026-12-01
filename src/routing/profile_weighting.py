"""Composing accessibility (physical) and sensory (crowding) weights for a
real routing profile -- e.g. "I need wheelchair accessibility AND want to
avoid crowded streets."

Kept as its own module, separate from weighting.py and sensory_weighting.py,
because composing two things is a different concern from defining either one
of them -- neither of those two modules needs to know the other exists.
"""

from src.graph.weighting import accessibility_weight
from src.graph.sensory_weighting import sensory_weight


def compose_edge_weight(attrs, crowding, profile):
    """Combine accessibility_weight() and sensory_weight() for one edge,
    according to which dimensions profile asks for.

    Both accessibility_weight() and sensory_weight() independently start
    from the same base = attrs.get("length", 1) and add their own penalty
    on top. Naively adding the two full weights together would count that
    base length twice. Instead, each dimension's PENALTY ALONE is extracted
    (full weight minus base) and only the base is added once at the end --
    that's the one subtlety this whole module exists to get right.

    profile is a dict:
        {"need_accessibility": bool, "avoid_crowding": bool | float}
    need_accessibility stays a hard boolean on purpose -- a physical barrier
    (stairs, no wheelchair access) is a real wall, not a preference, so there
    is no "avoid it 30% of the time" (see notes/11's "wall vs. preference"
    distinction). avoid_crowding is different: crowding is a preference, so
    it also accepts a severity in [0, 1] instead of just True/False -- 0 means
    "don't care", 1 means today's full-strength avoidance, and anything in
    between scales the crowding penalty proportionally. Passing True still
    works and is treated as severity 1 (bool(True) == 1 in Python, so no
    special-casing is needed). A flag left out behaves like 0/False.
    """
    base = attrs.get("length", 1)

    acc_penalty = 0
    if profile.get("need_accessibility"):
        acc_penalty = accessibility_weight(attrs) - base

    severity = profile.get("avoid_crowding", 0)
    sensory_penalty = 0
    if severity:
        sensory_penalty = (sensory_weight(attrs, crowding) - base) * severity

    return base + acc_penalty + sensory_penalty
