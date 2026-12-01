"""Composing accessibility (physical) and sensory (crowding) weights for a
real routing profile -- e.g. "I need wheelchair accessibility AND want to
avoid crowded streets."

Kept as its own module, separate from weighting.py and sensory_weighting.py,
because composing two things is a different concern from defining either one
of them -- neither of those two modules needs to know the other exists.
"""

from src.graph.weighting import accessibility_weight
from src.graph.sensory_weighting import sensory_weight
from src.graph.noise_weighting import noise_weight


def compose_edge_weight(attrs, crowding, profile, noise=None):
    """Combine accessibility_weight(), sensory_weight(), and noise_weight()
    for one edge, according to which dimensions profile asks for.

    accessibility_weight(), sensory_weight(), and noise_weight() all
    independently start from the same base = attrs.get("length", 1) and add
    their own penalty on top. Naively adding the full weights together would
    count that base length once per dimension. Instead, each dimension's
    PENALTY ALONE is extracted (full weight minus base) and only the base is
    added once at the end -- that's the one subtlety this whole module
    exists to get right.

    profile is a dict:
        {"need_accessibility": bool, "avoid_crowding": bool | float,
         "avoid_noise": bool | float}
    need_accessibility stays a hard boolean on purpose -- a physical barrier
    (stairs, no wheelchair access) is a real wall, not a preference, so there
    is no "avoid it 30% of the time" (see notes/11's "wall vs. preference"
    distinction). avoid_crowding and avoid_noise are both real preferences,
    so both accept a severity in [0, 1] instead of just True/False -- 0 means
    "don't care", 1 means full-strength avoidance, and anything in between
    scales that dimension's penalty proportionally. Passing True still works
    and is treated as severity 1 (bool(True) == 1 in Python, so no special-
    casing is needed). A flag left out behaves like 0/False.
    """
    base = attrs.get("length", 1)

    acc_penalty = 0
    if profile.get("need_accessibility"):
        acc_penalty = accessibility_weight(attrs) - base

    crowding_severity = profile.get("avoid_crowding", 0)
    sensory_penalty = 0
    if crowding_severity:
        sensory_penalty = (sensory_weight(attrs, crowding) - base) * crowding_severity

    noise_severity = profile.get("avoid_noise", 0)
    noise_penalty = 0
    if noise_severity:
        noise_penalty = (noise_weight(attrs, noise) - base) * noise_severity

    return base + acc_penalty + sensory_penalty + noise_penalty
