"""The matching algorithm. Pure Python: no database, no LLM, no clock.

Every pair is scored by code from tags that both people really have, then
the whole pool is paired at once so the total score is as high as possible.
"""

import math
from dataclasses import dataclass, field
from typing import Optional

import networkx as nx

ALGORITHM_VERSION = "matching-v2.1"


@dataclass(frozen=True)
class Weights:
    """Every tunable number in one place. Interest rarity stays the main driver;
    the multipliers together move a score by roughly 30% at most."""

    extra_tag: float = 0.5          # 2nd and 3rd shared tags count half
    max_extra_tags: int = 2
    private_tag: float = 0.5        # a private shared tag counts half, never alone
    broad_tag: float = 0.3          # a whole field ("music") counts far less than a specific interest
    complementary: float = 1.25     # one can teach what the other wants to learn
    theme_only: float = 0.3         # shared broad theme, when theme matching is on
    different_school: float = 1.10  # different schools: least likely to have met
    different_year: float = 1.05    # same school, different graduation year
    social_overlap: float = 0.15    # max penalty for sharing all known classmates
    repeated_topic: float = 0.80    # same headline tag as either person's last match
    was_unmatched: float = 1.15     # either person got no match in their last drop


@dataclass(frozen=True)
class Participant:
    id: int
    public: frozenset = frozenset()    # tags from public answers
    private: frozenset = frozenset()   # tags from v2-private answers (bonus only)
    teach: frozenset = frozenset()     # tags from the "teach" question
    learn: frozenset = frozenset()     # tags from the "learn" question
    themes: dict = field(default_factory=dict)  # public tag -> theme
    school: str = ""
    class_year: str = ""
    known: frozenset = frozenset()     # ids of classmates this person already knows
    last_tag: Optional[str] = None     # headline tag of their most recent match
    was_unmatched: bool = False        # opted in to their last drop but got nobody


@dataclass(frozen=True)
class PairScore:
    a: int
    b: int
    tag: str                 # the headline: a public tag, or a theme when kind == "theme"
    kind: str                # "specific" | "theme"
    score: float
    complementary: bool
    breakdown: dict


def rarity(holders, community):
    """How surprising it is to share a tag `holders` of `community` people have.

    2 of 200 -> 4.6, 40 of 200 -> 1.8, everyone -> 0.7. Always positive.
    """
    return math.log(1 + community / max(holders, 1))


def _is_complementary(tag, a, b):
    return (tag in a.teach and tag in b.learn) or (tag in b.teach and tag in a.learn)


def score_pair(a, b, tag_counts, community, weights=Weights(), theme_counts=None, theme_matching=False,
               broad=frozenset()):
    """Score one pair, or return None when they must not be matched.

    A pair needs at least one tag that is public for both people. That tag is
    the headline: the only thing a hint or reveal may ever be based on.
    `broad` holds the slugs of tags that name a whole field. They count for
    less, and one is the headline only when the pair shares nothing specific.
    """
    if a.id == b.id or b.id in a.known or a.id in b.known:
        return None

    def value(tag, private):
        v = rarity(tag_counts.get(tag, 2), community)
        if tag in broad:
            v *= weights.broad_tag
        if _is_complementary(tag, a, b):
            v *= weights.complementary
        return v * (weights.private_tag if private else 1.0)

    public_shared = a.public & b.public
    all_shared = (a.public | a.private) & (b.public | b.private)
    private_shared = all_shared - public_shared

    if public_shared:
        kind = "specific"
        ranked = sorted(public_shared, key=lambda t: (-value(t, False), t))
        ranked = [t for t in ranked if t not in broad] or ranked
        headline = ranked[0]
        # Prefer a headline neither person was matched on last time, if there is one.
        fresh = [t for t in ranked if t not in (a.last_tag, b.last_tag)]
        if fresh:
            headline = fresh[0]
        headline_value = value(headline, False)
        complementary = _is_complementary(headline, a, b)
    elif theme_matching:
        shared_themes = set(a.themes.values()) & set(b.themes.values()) - {""}
        if not shared_themes:
            return None
        kind = "theme"
        counts = theme_counts or {}
        headline = min(shared_themes, key=lambda t: (counts.get(t, 2), t))
        headline_value = weights.theme_only * rarity(counts.get(headline, 2), community)
        complementary = False
    else:
        return None

    others = sorted(
        [value(t, False) for t in public_shared if t != headline]
        + [value(t, True) for t in private_shared],
        reverse=True,
    )[: weights.max_extra_tags]
    interest = headline_value + weights.extra_tag * sum(others)

    multipliers = {}
    if a.school and b.school and a.school != b.school:
        multipliers["different_school"] = weights.different_school
    elif a.class_year and b.class_year and a.class_year != b.class_year:
        multipliers["different_year"] = weights.different_year
    union = a.known | b.known
    if union:
        overlap = len(a.known & b.known) / len(union)
        if overlap:
            multipliers["social_overlap"] = round(1 - weights.social_overlap * overlap, 4)
    if kind == "specific" and headline in (a.last_tag, b.last_tag):
        multipliers["repeated_topic"] = weights.repeated_topic
    if a.was_unmatched or b.was_unmatched:
        multipliers["was_unmatched"] = weights.was_unmatched

    score = interest
    for factor in multipliers.values():
        score *= factor
    low, high = sorted((a.id, b.id))
    return PairScore(
        a=low, b=high, tag=headline, kind=kind, score=round(score, 4), complementary=complementary,
        breakdown={
            "headline": round(headline_value, 4),
            "extra_tags": round(weights.extra_tag * sum(others), 4),
            "shared_public": len(public_shared),
            "shared_private": len(private_shared),
            "multipliers": multipliers,
            **({"broad_headline": True} if kind == "specific" and headline in broad else {}),
        },
    )


def candidate_pairs(participants, tag_counts, community, blocked=frozenset(), weights=Weights(),
                    theme_counts=None, theme_matching=False, broad=frozenset()):
    """Score every allowed pair. `blocked` holds frozenset({id, id}) pairs."""
    people = sorted(participants, key=lambda p: p.id)
    pairs = []
    for i, a in enumerate(people):
        for b in people[i + 1:]:
            if frozenset((a.id, b.id)) in blocked:
                continue
            scored = score_pair(a, b, tag_counts, community, weights, theme_counts, theme_matching, broad)
            if scored is not None:
                pairs.append(scored)
    return pairs


def choose_pairs(pairs):
    """Pick pairs so nobody appears twice and the total score is highest.

    This is maximum-weight matching on a graph (the blossom algorithm), which
    looks at the whole pool at once instead of pairing first come, first served.
    """
    graph = nx.Graph()
    by_edge = {}
    for pair in sorted(pairs, key=lambda p: (p.a, p.b)):
        graph.add_edge(pair.a, pair.b, weight=pair.score)
        by_edge[(pair.a, pair.b)] = pair
    chosen = nx.max_weight_matching(graph, maxcardinality=False)
    return sorted((by_edge[tuple(sorted(edge))] for edge in chosen), key=lambda p: (-p.score, p.a))


def match_pool(participants, tag_counts, community, blocked=frozenset(), weights=Weights(),
               theme_counts=None, theme_matching=False, broad=frozenset()):
    return choose_pairs(
        candidate_pairs(participants, tag_counts, community, blocked, weights, theme_counts, theme_matching, broad)
    )
