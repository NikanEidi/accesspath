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

    profile is a dict with two optional boolean flags:
        {"need_accessibility": bool, "avoid_crowding": bool}
    A flag left out behaves the same as False (that dimension contributes
    no penalty). If neither flag is set, this just returns the base length.
    """
    base = attrs.get("length", 1)

    acc_penalty = 0
    if profile.get("need_accessibility"):
        acc_penalty = accessibility_weight(attrs) - base

    sensory_penalty = 0
    if profile.get("avoid_crowding"):
        sensory_penalty = sensory_weight(attrs, crowding) - base

    return base + acc_penalty + sensory_penalty
