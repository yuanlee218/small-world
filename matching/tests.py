"""Tests for tagging, matching, hints and the organizer page.

Nothing here calls the real LLM. Model calls are replaced by small fakes, and
OPENROUTER_API_KEY is forced empty or fake so a real request cannot happen.
"""

import json
import os
import random
import re
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from accounts.models import LEGACY_POLICY, V2_POLICY, KnownClassmate, ProfileAnswer, StudentProfile
from accounts.questionnaire import question_bank
from accounts.questionnaire_backend import QuestionnaireBackend
from drops.models import WeeklyOptIn

from . import diagnostics, engine, hints, llm, tagging
from .demo import COMMUNITY_SIZE, _plan_community
from .demo_catalog import CATALOG, FILM_CAMERA_REPAIR
from .engine import Participant, Weights, rarity, score_pair
from .evaluation import load_cases, load_hint_labels, run_eval, run_hint_eval
from .models import AnswerTag, AnswerTagging, DropRun, Match, Tag, text_hash
from .services import build_pool, current_match_state, discard_preview, prepare_drop, publish_drop, run_drop

DROP = date(2026, 12, 2)
User = get_user_model()


def person(pk, public=(), **kwargs):
    return Participant(id=pk, public=frozenset(public), **{
        k: frozenset(v) if k in {"private", "teach", "learn", "known"} else v for k, v in kwargs.items()
    })


COUNTS = {"subway-maps": 2, "ghibli": 40, "tennis": 20, "pens": 5}


class ScoringTests(SimpleTestCase):
    def test_rarer_shared_tag_scores_higher(self):
        self.assertGreater(rarity(2, 200), rarity(40, 200))
        self.assertGreater(rarity(200, 200), 0)
        rare = score_pair(person(1, ["subway-maps"]), person(2, ["subway-maps"]), COUNTS, 200)
        common = score_pair(person(1, ["ghibli"]), person(2, ["ghibli"]), COUNTS, 200)
        self.assertGreater(rare.score, common.score)

    def test_no_shared_public_tag_means_no_pair(self):
        self.assertIsNone(score_pair(person(1, ["ghibli"]), person(2, ["tennis"]), COUNTS, 200))

    def test_headline_is_the_rarest_shared_tag_and_others_count_half(self):
        scored = score_pair(person(1, ["subway-maps", "ghibli"]), person(2, ["subway-maps", "ghibli"]), COUNTS, 200)
        self.assertEqual(scored.tag, "subway-maps")
        expected = rarity(2, 200) + 0.5 * rarity(40, 200)
        self.assertAlmostEqual(scored.score, expected, places=3)

    def test_private_overlap_adds_points_but_never_makes_a_pair(self):
        only_private = score_pair(person(1, ["ghibli"], private=["pens"]),
                                  person(2, ["tennis"], private=["pens"]), COUNTS, 200)
        self.assertIsNone(only_private)
        plain = score_pair(person(1, ["ghibli"]), person(2, ["ghibli"]), COUNTS, 200)
        boosted = score_pair(person(1, ["ghibli"], private=["pens"]),
                             person(2, ["ghibli"], private=["pens"]), COUNTS, 200)
        self.assertGreater(boosted.score, plain.score)
        self.assertEqual(boosted.tag, "ghibli")  # the private tag is never the headline

    def test_private_tag_is_never_the_headline_even_when_rarer(self):
        scored = score_pair(person(1, ["ghibli"], private=["subway-maps"]),
                            person(2, ["ghibli", "subway-maps"]), COUNTS, 200)
        self.assertEqual(scored.tag, "ghibli")

    def test_teach_and_learn_on_the_same_tag_is_a_bonus(self):
        plain = score_pair(person(1, ["tennis"]), person(2, ["tennis"]), COUNTS, 200)
        fit = score_pair(person(1, ["tennis"], teach=["tennis"]), person(2, ["tennis"], learn=["tennis"]), COUNTS, 200)
        self.assertTrue(fit.complementary)
        self.assertAlmostEqual(fit.score, plain.score * 1.25, places=3)
        both_teach = score_pair(person(1, ["tennis"], teach=["tennis"]), person(2, ["tennis"], teach=["tennis"]), COUNTS, 200)
        self.assertFalse(both_teach.complementary)

    def test_knowing_each_other_in_either_direction_blocks_the_pair(self):
        self.assertIsNone(score_pair(person(1, ["ghibli"], known=[2]), person(2, ["ghibli"]), COUNTS, 200))
        self.assertIsNone(score_pair(person(1, ["ghibli"]), person(2, ["ghibli"], known=[1]), COUNTS, 200))

    def test_small_adjustments(self):
        base = score_pair(person(1, ["ghibli"]), person(2, ["ghibli"]), COUNTS, 200).score
        school = score_pair(person(1, ["ghibli"], school="law", class_year="2027"),
                            person(2, ["ghibli"], school="management", class_year="2027"), COUNTS, 200)
        self.assertAlmostEqual(school.score, base * 1.10, places=3)
        year = score_pair(person(1, ["ghibli"], school="law", class_year="2027"),
                          person(2, ["ghibli"], school="law", class_year="2028"), COUNTS, 200)
        self.assertAlmostEqual(year.score, base * 1.05, places=3)
        friends = score_pair(person(1, ["ghibli"], known=[7, 8]), person(2, ["ghibli"], known=[7, 8]), COUNTS, 200)
        self.assertAlmostEqual(friends.score, base * 0.85, places=3)
        repeat = score_pair(person(1, ["ghibli"], last_tag="ghibli"), person(2, ["ghibli"]), COUNTS, 200)
        self.assertAlmostEqual(repeat.score, base * 0.80, places=3)
        owed = score_pair(person(1, ["ghibli"], was_unmatched=True), person(2, ["ghibli"]), COUNTS, 200)
        self.assertAlmostEqual(owed.score, base * 1.15, places=3)

    def test_adjustments_never_outweigh_a_clearly_better_interest(self):
        """A rare overlap with every penalty still beats a common one with every bonus."""
        worst_rare = score_pair(person(1, ["subway-maps"], known=[7], last_tag="subway-maps"),
                                person(2, ["subway-maps"], known=[7]), COUNTS, 200)
        best_common = score_pair(person(3, ["ghibli"], school="law", was_unmatched=True),
                                 person(4, ["ghibli"], school="art"), COUNTS, 200)
        self.assertGreater(worst_rare.score, best_common.score)

    def test_a_fresh_topic_is_preferred_as_headline(self):
        scored = score_pair(person(1, ["subway-maps", "pens"], last_tag="subway-maps"),
                            person(2, ["subway-maps", "pens"]), COUNTS, 200)
        self.assertEqual(scored.tag, "pens")
        self.assertNotIn("repeated_topic", scored.breakdown["multipliers"])

    def test_a_broad_field_counts_for_less_and_only_leads_when_nothing_specific_is_shared(self):
        counts = {**COUNTS, "music": 2}
        broad = frozenset({"music"})
        plain = score_pair(person(1, ["music"]), person(2, ["music"]), counts, 200)
        marked = score_pair(person(1, ["music"]), person(2, ["music"]), counts, 200, broad=broad)
        self.assertAlmostEqual(marked.score, plain.score * 0.3, places=3)
        self.assertTrue(marked.breakdown["broad_headline"])
        # "music" looks rarer than "ghibli", but the specific tag is the headline.
        both = score_pair(person(1, ["music", "ghibli"]), person(2, ["music", "ghibli"]), counts, 200, broad=broad)
        self.assertEqual(both.tag, "ghibli")
        self.assertNotIn("broad_headline", both.breakdown)
        self.assertAlmostEqual(both.score, rarity(40, 200) + 0.5 * 0.3 * rarity(2, 200), places=3)

    def test_theme_matching_is_off_unless_asked_for(self):
        a = Participant(id=1, public=frozenset(["subway-maps"]), themes={"subway-maps": "maps"})
        b = Participant(id=2, public=frozenset(["sea-charts"]), themes={"sea-charts": "maps"})
        self.assertIsNone(score_pair(a, b, COUNTS, 200))
        themed = score_pair(a, b, COUNTS, 200, theme_counts={"maps": 2}, theme_matching=True)
        self.assertEqual((themed.kind, themed.tag), ("theme", "maps"))
        specific = score_pair(person(1, ["subway-maps"]), person(2, ["subway-maps"]), COUNTS, 200)
        self.assertLess(themed.score, specific.score)


class PoolMatchingTests(SimpleTestCase):
    def test_each_person_is_paired_at_most_once_and_total_score_is_best(self):
        # 1 and 2 share the rare tag. Pairing them leaves 3 and 4 for each other,
        # which beats greedy alternatives such as 1+3.
        people = [person(1, ["subway-maps", "ghibli"]), person(2, ["subway-maps"]),
                  person(3, ["ghibli", "tennis"]), person(4, ["tennis"]), person(5, ["pens"])]
        pairs = engine.match_pool(people, COUNTS, 200)
        self.assertEqual({(p.a, p.b) for p in pairs}, {(1, 2), (3, 4)})
        seen = [x for p in pairs for x in (p.a, p.b)]
        self.assertEqual(len(seen), len(set(seen)))

    def test_a_specific_overlap_beats_a_rare_looking_broad_one(self):
        counts = {**COUNTS, "music": 2}
        people = [person(1, ["music"]), person(2, ["music", "ghibli"]), person(3, ["ghibli"])]
        self.assertEqual({(p.a, p.b) for p in engine.match_pool(people, counts, 200)}, {(1, 2)})
        marked = engine.match_pool(people, counts, 200, broad=frozenset({"music"}))
        self.assertEqual({(p.a, p.b) for p in marked}, {(2, 3)})

    def test_blocked_pairs_are_skipped(self):
        people = [person(1, ["subway-maps"]), person(2, ["subway-maps"])]
        self.assertEqual(engine.match_pool(people, COUNTS, 200, blocked={frozenset((1, 2))}), [])

    def test_same_input_gives_same_pairs(self):
        people = [person(i, ["ghibli"]) for i in range(1, 9)]
        first = engine.match_pool(people, COUNTS, 200)
        second = engine.match_pool(list(reversed(people)), COUNTS, 200)
        self.assertEqual(first, second)


class DemoCatalogTests(SimpleTestCase):
    def test_seeded_profiles_have_long_tail_interests_and_varied_wording(self):
        keys = {key for key, _, _ in question_bank()}
        people = _plan_community(random.Random(656), keys)
        self.assertEqual(len(people), COMMUNITY_SIZE)
        tag_holders = Counter(slug for person in people for _, _, _, slug in person["answers"])
        answer_texts = [text for person in people for _, text, _, _ in person["answers"]]

        self.assertGreaterEqual(sum(count <= 3 for count in tag_holders.values()), 10)
        self.assertGreaterEqual(len(set(answer_texts)) / len(answer_texts), 0.25)


def fake_model(answers_to_tags):
    """A stand-in for the LLM: returns preset tags per question key."""
    def complete(system, user, schema_name, schema, **kwargs):
        import json
        asked = json.loads(user)["answers"]
        return {"answers": [
            {"question_key": a["question_key"], "tags": answers_to_tags.get(a["text"], [])} for a in asked
        ]}
    return complete


def tag(raw, label, existing="", theme="", breadth="specific"):
    return {"raw_tag": raw, "existing_slug": existing, "label": label, "theme": theme, "breadth": breadth}


class ExtractTagsTests(SimpleTestCase):
    def test_synonym_reuses_the_existing_tag(self):
        vocabulary = [{"slug": "film-camera-repair", "label": "film camera repair"}]
        out = tagging.extract_tags(
            [{"question_key": "weekend", "text": "restoring analog cameras"}], vocabulary,
            complete=fake_model({"restoring analog cameras": [tag("restoring analog cameras", "analog camera restoration", "film-camera-repair")]}),
        )
        self.assertEqual(out["weekend"][0]["slug"], "film-camera-repair")
        self.assertEqual(out["weekend"][0]["label"], "film camera repair")
        self.assertFalse(out["weekend"][0]["is_new"])

    def test_new_label_that_collides_with_an_existing_slug_is_not_duplicated(self):
        vocabulary = [{"slug": "old-subway-maps", "label": "old subway maps"}]
        out = tagging.extract_tags(
            [{"question_key": "collect", "text": "x"}], vocabulary,
            complete=fake_model({"x": [tag("x", "Old  Subway Maps")]}),
        )
        self.assertEqual((out["collect"][0]["slug"], out["collect"][0]["is_new"]), ("old-subway-maps", False))

    def test_invented_existing_slug_becomes_a_new_tag(self):
        out = tagging.extract_tags(
            [{"question_key": "collect", "text": "x"}], [],
            complete=fake_model({"x": [tag("x", "sea charts", existing="made-up")]}),
        )
        self.assertEqual((out["collect"][0]["slug"], out["collect"][0]["is_new"]), ("sea-charts", True))

    def test_sensitive_duplicate_extra_and_unknown_items_are_dropped(self):
        out = tagging.extract_tags(
            [{"question_key": "weekend", "text": "x"}], [],
            complete=lambda *a, **k: {"answers": [
                {"question_key": "weekend", "tags": [
                    tag("visa status", "visa status"), tag("a", "tennis"), tag("b", "Tennis"),
                    tag("c", "chess"), tag("d", "go"), tag("e", "bridge"),
                ]},
                {"question_key": "not-asked", "tags": [tag("z", "zzz")]},
            ]},
        )
        self.assertEqual([t["slug"] for t in out["weekend"]], ["tennis", "chess", "go"])
        self.assertNotIn("not-asked", out)

    def test_sensitive_phrase_variants_are_dropped(self):
        out = tagging.extract_tags(
            [{"question_key": "niche_topic", "text": "x"}], [],
            complete=lambda *a, **k: {"answers": [{"question_key": "niche_topic", "tags": [
                tag("sexual orientation", "sexual orientation"),
                tag("financial situation", "financial situation"),
            ]}]},
        )
        self.assertEqual(out["niche_topic"], [])

    def test_plain_personal_wording_is_dropped_even_if_the_model_returns_it(self):
        wordings = ["my religious beliefs", "my political views", "an anxiety disorder", "diagnosed with adhd",
                    "gender identity", "my visa status", "being undocumented", "paying off student loans",
                    "credit card debt"]
        for raw in wordings:
            with self.subTest(raw=raw):
                out = tagging.extract_tags(
                    [{"question_key": "k", "text": "x"}], [],
                    complete=lambda *a, **k: {"answers": [{"question_key": "k", "tags": [tag(raw, "something bland")]}]},
                )
                self.assertEqual(out["k"], [])

    def test_standalone_health_tags_are_dropped(self):
        labels = ["depression", "ADHD", "cancer", "diabetes"]
        for label in labels:
            with self.subTest(label=label):
                out = tagging.extract_tags(
                    [{"question_key": "k", "text": label}], [],
                    complete=fake_model({label: [tag(label, label)]}),
                )
                self.assertEqual(out["k"], [])

    def test_interests_that_only_sound_sensitive_are_kept(self):
        interests = {
            "Hindustani classical music, especially sitar ragas": "hindustani classical music",
            "Collecting Depression glass from the 1930s": "depression glass",
            "Roman Republican coinage": "roman republican coinage",
            "Pipe organ music and the big church organs it is played on": "pipe organ music",
            "NBA salary cap strategy": "nba salary cap strategy",
            "Behavioral finance and why people make odd money decisions": "behavioral finance",
            "Islamic geometric tile patterns": "islamic geometric patterns",
            "Christian Dior's 1950s couture": "christian dior couture",
            "Election night data visualisations": "election data visualisation",
            "Art therapy style doodling to unwind": "art therapy doodling",
            "Interested in debt capital markets": "debt capital markets",
            "Cancer biology research": "cancer biology",
            # A hobby mentioned next to something private is still a hobby.
            "Knitting hats for my church's winter drive": "knitting hats",
            "Yoga, which keeps my anxiety in check": "yoga",
            "Investing part of my salary in index funds": "index fund investing",
        }
        answers = [{"question_key": f"q{n}", "text": text} for n, text in enumerate(interests)]
        out = tagging.extract_tags(
            answers, [], complete=fake_model({text: [tag(text, label)] for text, label in interests.items()})
        )
        self.assertEqual({t["label"] for found in out.values() for t in found}, set(interests.values()))

    def test_religion_and_politics_are_kept_as_activities(self):
        labels = ["church volunteering", "bible study", "gospel choir", "campaign volunteering", "political debate"]
        answers = [{"question_key": f"q{n}", "text": label} for n, label in enumerate(labels)]
        out = tagging.extract_tags(answers, [], complete=fake_model({label: [tag(label, label)] for label in labels}))
        self.assertEqual({t["label"] for found in out.values() for t in found}, set(labels))
        # A passing "my ..." in the person's own wording does not make the activity a belief.
        out = tagging.extract_tags(
            [{"question_key": "weekend", "text": "x"}], [],
            complete=fake_model({"x": [tag("Campaigning for my political party", "campaign volunteering")]}),
        )
        self.assertEqual([t["slug"] for t in out["weekend"]], ["campaign-volunteering"])
        self.assertIn("never a belief or identity", tagging.SYSTEM_PROMPT)

    def test_wrong_shape_is_an_error(self):
        with self.assertRaises(llm.LLMError):
            tagging.extract_tags([{"question_key": "k", "text": "x"}], [], complete=lambda *a, **k: {"answers": "no"})


@override_settings(OPENROUTER_API_KEY="", SMALL_WORLD_TAG_ON_SAVE=False)
class TagUserTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="tagger")

    def answer(self, key, text, private=False, policy=V2_POLICY):
        return ProfileAnswer.objects.create(user=self.user, question_key=key, answer=text,
                                            is_private=private, privacy_policy_version=policy)

    def test_tags_are_stored_and_untouched_answers_are_not_sent_again(self):
        self.answer("niche_topic", "old film cameras")
        model = fake_model({"old film cameras": [tag("old film cameras", "film camera repair", theme="film photography")]})
        self.assertEqual(tagging.tag_user(self.user, complete=model), 1)
        self.assertEqual(Tag.objects.get().theme, "film photography")
        self.assertEqual(AnswerTag.objects.count(), 1)

        def must_not_run(*a, **k):
            raise AssertionError("an unchanged answer was sent to the model again")
        self.assertEqual(tagging.tag_user(self.user, complete=must_not_run), 0)

    def test_two_wordings_from_two_students_share_one_tag(self):
        other = User.objects.create_user(username="other")
        self.answer("niche_topic", "I repair old film cameras.")
        ProfileAnswer.objects.create(user=other, question_key="weekend", answer="I restore vintage analog cameras.",
                                     privacy_policy_version=V2_POLICY)
        tagging.tag_user(self.user, complete=fake_model(
            {"I repair old film cameras.": [tag("repair old film cameras", "film camera repair")]}))

        def second(system, user, *a, **k):
            import json
            sent = json.loads(user)
            self.assertIn({"slug": "film-camera-repair", "label": "film camera repair"}, sent["existing_tags"])
            return {"answers": [{"question_key": "weekend", "tags": [
                tag("restore vintage analog cameras", "analog camera restoration", "film-camera-repair")]}]}
        tagging.tag_user(other, complete=second)
        self.assertEqual(Tag.objects.count(), 1)
        self.assertEqual(Tag.objects.get().answer_tags.count(), 2)

    def test_breadth_is_stored_with_a_new_tag_and_settled_by_its_first_holder(self):
        self.answer("niche_topic", "music")
        tagging.tag_user(self.user, complete=fake_model({"music": [tag("music", "music", breadth="broad")]}))
        other = User.objects.create_user(username="other")
        ProfileAnswer.objects.create(user=other, question_key="weekend", answer="tunes and chess",
                                     privacy_policy_version=V2_POLICY)
        tagging.tag_user(other, complete=fake_model({"tunes and chess": [
            tag("tunes", "music", existing="music", breadth="specific"), tag("chess", "chess")]}))
        self.assertEqual(dict(Tag.objects.values_list("slug", "is_broad")), {"music": True, "chess": False})
        WeeklyOptIn.objects.create(drop_date=DROP, student=self.user)
        self.assertEqual(build_pool(DROP)[-1], frozenset({"music"}))

    def test_existing_tag_is_promoted_when_retagged_as_broad(self):
        Tag.objects.create(slug="music", label="Music")
        self.answer("niche_topic", "I like music")
        tagging.tag_user(self.user, complete=fake_model({"I like music": [
            tag("music", "music", existing="music", breadth="broad")
        ]}))
        self.assertTrue(Tag.objects.get(slug="music").is_broad)

    def test_edited_answer_is_retagged_and_stale_tags_stop_counting(self):
        answer = self.answer("niche_topic", "chess")
        tagging.tag_user(self.user, complete=fake_model({"chess": [tag("chess", "chess")]}))
        answer.answer = "bouldering"
        answer.save()
        self.assertFalse(answer.tagging.is_current())
        WeeklyOptIn.objects.create(drop_date=DROP, student=self.user)
        participants, counts, *_ = build_pool(DROP)
        self.assertEqual(participants, [])
        self.assertEqual(counts, {})
        tagging.tag_user(self.user, complete=fake_model({"bouldering": [tag("bouldering", "bouldering")]}))
        self.assertEqual(list(AnswerTag.objects.values_list("tag__slug", flat=True)), ["bouldering"])

    def test_legacy_private_answers_are_never_sent_but_v2_private_ones_are(self):
        self.answer("niche_topic", "secret old", private=True, policy=LEGACY_POLICY)
        self.answer("collect", "secret new", private=True, policy=V2_POLICY)
        sent = []

        def model(system, user, *a, **k):
            import json
            sent.extend(x["text"] for x in json.loads(user)["answers"])
            return {"answers": []}
        tagging.tag_user(self.user, complete=model)
        self.assertEqual(sent, ["secret new"])

    def test_model_failure_stores_nothing_and_does_not_raise_from_tag_pending(self):
        self.answer("niche_topic", "chess")

        def broken(*a, **k):
            raise llm.LLMError("down")
        with patch("matching.llm.complete_json", broken):
            self.assertEqual(tagging.tag_pending([self.user]), (0, 1))
        self.assertFalse(AnswerTagging.objects.exists())


class HintTests(SimpleTestCase):
    def test_leak_check(self):
        self.assertTrue(hints.reveals("You both love old subway maps.", "old subway maps"))
        self.assertTrue(hints.reveals("You both care about a map of the city.", "old subway maps"))
        self.assertFalse(hints.reveals("You both cross a city without leaving the table.", "old subway maps"))

    def test_every_seeded_hint_keeps_its_secret(self):
        for slug, label, _, hint, activity in [e[:5] for e in CATALOG] + [FILM_CAMERA_REPAIR]:
            with self.subTest(slug=slug):
                self.assertFalse(hints.reveals(hint, label), hint)
                self.assertFalse(hints.reveals(activity, label), activity)

    def test_leaking_or_unknown_hints_are_rejected(self):
        out = hints.write_hints(
            {"tennis": "tennis", "chess-openings": "chess openings"},
            complete=lambda *a, **k: {"hints": [
                {"slug": "tennis", "hint": "You both love tennis.", "activity": "Play."},
                {"slug": "chess-openings", "hint": "You both care about the first few moves.", "activity": "Play a quick game."},
                {"slug": "other", "hint": "x", "activity": "y"},
            ]},
        )
        self.assertEqual(list(out), ["chess-openings"])

    def test_banned_words_are_what_the_leak_check_looks_for(self):
        self.assertEqual(hints.banned_words("old subway maps"), ["map", "maps", "subway"])
        for _, label, *_ in [*CATALOG, FILM_CAMERA_REPAIR]:
            for word in hints.banned_words(label):
                with self.subTest(label=label, word=word):
                    self.assertTrue(hints.reveals(f"You both enjoy {word} a lot.", label))

    def test_the_model_is_told_which_words_to_avoid(self):
        sent = []

        def model(system, user, *a, **k):
            sent.append(json.loads(user))
            return {"hints": [{"slug": "old-subway-maps", "hint": "You both cross a city without leaving the table.",
                               "activity": "Bring one thing you could unfold."}]}
        out = hints.write_hints({"old-subway-maps": "old subway maps"}, complete=model)
        self.assertEqual(sent, [{"interests": [
            {"slug": "old-subway-maps", "label": "old subway maps", "banned": ["map", "maps", "subway"]}]}])
        self.assertIn('"banned"', hints.SYSTEM_PROMPT)
        self.assertEqual(out["old-subway-maps"],
                         ("You both cross a city without leaving the table.", "Bring one thing you could unfold."))

    def test_a_line_that_gives_it_away_is_asked_for_once_more(self):
        sent = []

        def model(system, user, *a, **k):
            sent.append(json.loads(user)["interests"])
            if len(sent) == 1:
                return {"hints": [
                    {"slug": "tennis", "hint": "You both love tennis.", "activity": "Hit a few balls."},
                    {"slug": "chess-openings", "hint": "You both care about the first few moves.", "activity": "Play a quick game."},
                ]}
            return {"hints": [{"slug": "tennis", "hint": "You both chase a fuzzy yellow ball.", "activity": "Not needed."}]}
        out = hints.write_hints({"tennis": "tennis", "chess-openings": "chess openings"}, complete=model)
        # Only the interest that failed goes back, with the word that gave it away.
        self.assertEqual(sent[1:], [[
            {"slug": "tennis", "label": "tennis", "banned": hints.banned_words("tennis"), "rejected": ["tennis"]}]])
        # The activity from the first try was fine, so it is kept.
        self.assertEqual(out["tennis"], ("You both chase a fuzzy yellow ball.", "Hit a few balls."))
        self.assertEqual(out["chess-openings"], ("You both care about the first few moves.", "Play a quick game."))

    def test_a_leaky_activity_does_not_cost_the_hint(self):
        calls = []

        def model(*a, **k):
            calls.append(1)
            return {"hints": [{"slug": "tennis", "hint": "You both chase a fuzzy yellow ball.",
                               "activity": "Meet for a friendly tennis rally."}]}
        out = hints.write_hints({"tennis": "tennis"}, complete=model)
        self.assertEqual(out, {"tennis": ("You both chase a fuzzy yellow ball.", hints.FALLBACK_ACTIVITY)})
        self.assertEqual(len(calls), hints.ATTEMPTS)

    def test_second_try_respects_the_deadline_and_may_fail_quietly(self):
        labels = {"tennis": "tennis", "chess-openings": "chess openings"}
        first = {"hints": [
            {"slug": "tennis", "hint": "You both love tennis.", "activity": "Hit a few balls."},
            {"slug": "chess-openings", "hint": "You both care about the first few moves.", "activity": "Play a quick game."},
        ]}
        calls = []

        def model(*a, **k):
            calls.append(1)
            return first
        out = hints.write_hints(labels, complete=model, deadline=time.monotonic() - 1)
        self.assertEqual((list(out), len(calls)), (["chess-openings"], 1))

        replies = iter([first])

        def then_down(*a, **k):
            try:
                return next(replies)
            except StopIteration:
                raise llm.LLMError("down") from None
        with self.assertLogs("matching.hints", level="WARNING"):
            self.assertEqual(list(hints.write_hints(labels, complete=then_down)), ["chess-openings"])

        def down(*a, **k):
            raise llm.LLMError("down")
        with self.assertRaises(llm.LLMError):
            hints.write_hints(labels, complete=down)


class PipelineMixin:
    """Helpers to build tagged students without any model call."""

    def student(self, username, answers, school="management", class_year="2027", opted_in=True):
        user = User.objects.create_user(username=username, email=f"{username}@yale.edu", first_name=username.title())
        StudentProfile.objects.create(user=user, school=school, class_year=class_year)
        for key, text, slug, private in answers:
            answer = ProfileAnswer.objects.create(user=user, question_key=key, answer=text, is_private=private,
                                                  privacy_policy_version=V2_POLICY)
            AnswerTagging.objects.create(answer=answer, text_hash=text_hash(text), source="seed")
            tag_obj, _ = Tag.objects.get_or_create(slug=slug, defaults={"label": slug.replace("-", " ")})
            AnswerTag.objects.create(answer=answer, tag=tag_obj, raw_tag=text)
        if opted_in:
            WeeklyOptIn.objects.create(drop_date=DROP, student=user)
        return user


@override_settings(OPENROUTER_API_KEY="", SMALL_WORLD_TAG_ON_SAVE=False)
class RunDropTests(PipelineMixin, TestCase):
    def setUp(self):
        self.alex = self.student("alex", [("niche_topic", "I repair old film cameras.", "film-camera-repair", False)])
        self.sam = self.student("sam", [("weekend", "I restore vintage analog cameras.", "film-camera-repair", False)])
        self.jamie = self.student("jamie", [("teach", "sourdough", "sourdough-baking", False)])
        self.robin = self.student("robin", [("collect", "pens", "film-camera-repair", True)])

    def test_two_wordings_one_tag_one_published_pair(self):
        run = run_drop(DROP)
        self.assertEqual((run.status, run.pair_count, run.pool_size, run.eligible_count), ("complete", 1, 4, 3))
        match = Match.objects.get()
        self.assertEqual({match.student_a, match.student_b}, {self.alex, self.sam})
        self.assertEqual(match.shared_tag.slug, "film-camera-repair")
        self.assertIsNotNone(match.published_at)
        self.assertTrue(match.hint)
        self.assertFalse(hints.reveals(match.hint, match.shared_tag.label))
        self.assertEqual(match.reveal_text(), "film camera repair")

    def test_running_again_changes_nothing(self):
        first = run_drop(DROP)
        match = Match.objects.get()
        self.student("late", [("niche_topic", "cameras", "film-camera-repair", False)])
        again = run_drop(DROP)
        self.assertEqual(again.pk, first.pk)
        self.assertEqual(Match.objects.get().public_id, match.public_id)
        self.assertEqual(Match.objects.count(), 1)

    def test_interrupted_run_keeps_its_pairs_and_then_publishes(self):
        with patch("matching.services.hints.ensure_hints", side_effect=RuntimeError("crash")):
            with self.assertRaises(RuntimeError):
                run_drop(DROP)
        unpublished = Match.objects.get()
        self.assertIsNone(unpublished.published_at)
        self.assertEqual(current_match_state(self.alex), ("waiting", None))
        run = run_drop(DROP)
        self.assertEqual(run.status, "complete")
        self.assertEqual(Match.objects.get().public_id, unpublished.public_id)
        self.assertIsNotNone(Match.objects.get().published_at)

    def test_a_prepared_drop_is_invisible_until_published_and_can_be_discarded(self):
        run = prepare_drop(DROP, use_llm=False)
        self.assertEqual((run.status, run.pair_count), ("pending", 1))
        self.assertEqual(current_match_state(self.alex), ("waiting", None))
        chosen = run.matches.get().public_id
        self.assertEqual(prepare_drop(DROP, use_llm=False).matches.get().public_id, chosen)

        self.assertTrue(discard_preview(DROP))
        self.assertFalse(DropRun.objects.exists() or Match.objects.exists())
        self.assertFalse(discard_preview(DROP))

        published = publish_drop(prepare_drop(DROP, use_llm=False))
        self.assertEqual(published.status, "complete")
        self.assertEqual(current_match_state(self.alex)[0], "matched")
        self.assertTrue(Match.objects.get().hint)
        self.assertFalse(discard_preview(DROP))  # a published drop is never touched
        self.assertEqual(publish_drop(published).completed_at, published.completed_at)
        self.assertEqual(Match.objects.count(), 1)

    def test_preparing_starts_over_when_another_request_discards_the_preview(self):
        calls = []

        def another_request_recomputes(users, deadline=None):
            calls.append(1)
            if len(calls) == 1:  # only the first attempt is interrupted
                self.assertTrue(discard_preview(DROP))
            return 0, 0

        with patch("matching.services.tagging.tag_pending", another_request_recomputes):
            run = prepare_drop(DROP)
        self.assertEqual((len(calls), run.status, run.pair_count), (2, "pending", 1))
        self.assertEqual(run.matches.count(), 1)
        self.assertEqual(DropRun.objects.count(), 1)

        # If it keeps happening, the request gives up loudly instead of looping forever.
        with patch("matching.services.tagging.tag_pending", lambda users, deadline=None: discard_preview(DROP) and (0, 0)):
            with self.assertRaises(RuntimeError):
                prepare_drop(DROP)

    def test_publishing_refuses_a_preview_that_is_gone_or_has_changed(self):
        stale = prepare_drop(DROP, use_llm=False)
        discard_preview(DROP)
        self.assertIsNone(publish_drop(stale))  # recomputed by someone else: nothing to publish
        self.assertFalse(DropRun.objects.exists())

        fresh = prepare_drop(DROP, use_llm=False)
        self.assertIsNone(publish_drop(fresh, expected_pairs=0))  # not what the organizer saw
        self.assertEqual(Match.objects.published().count(), 0)
        self.assertEqual(current_match_state(self.alex), ("waiting", None))
        self.assertEqual(publish_drop(fresh, expected_pairs=1).status, "complete")
        self.assertEqual(Match.objects.published().count(), 1)

    def test_not_opted_in_private_only_and_known_classmates_are_never_paired(self):
        WeeklyOptIn.objects.filter(student=self.sam).delete()
        self.assertEqual(run_drop(DROP).pair_count, 0)  # robin's only tag is private

    def test_known_classmate_email_blocks_the_pair_in_either_direction(self):
        KnownClassmate.objects.create(user=self.sam, email="ALEX@yale.edu")
        self.assertEqual(run_drop(DROP).pair_count, 0)
        self.assertEqual(KnownClassmate.objects.get().known_user, self.alex)

    def test_earlier_pair_is_not_matched_again(self):
        earlier = DropRun.objects.create(drop_date=date(2026, 11, 25), status="complete", algorithm_version="t")
        a, b = sorted([self.alex, self.sam], key=lambda u: u.pk)
        Match.objects.create(run=earlier, drop_date=earlier.drop_date, student_a=a, student_b=b,
                             shared_tag=Tag.objects.get(slug="film-camera-repair"), score=1, algorithm_version="t")
        self.assertEqual(run_drop(DROP).pair_count, 0)

    def test_what_each_student_sees(self):
        outsider = self.student("outsider", [("niche_topic", "x", "x", False)], opted_in=False)
        self.assertEqual(current_match_state(outsider), (None, None))
        self.assertEqual(current_match_state(self.alex), ("waiting", None))
        run_drop(DROP)
        state, match = current_match_state(self.alex)
        self.assertEqual(state, "matched")
        self.assertEqual(match.partner_of(self.alex), self.sam)
        self.assertEqual(current_match_state(self.jamie), ("no_match", None))

    def test_hiding_the_answer_after_matching_makes_the_interest_unavailable(self):
        run_drop(DROP)
        match = Match.objects.get()
        self.assertTrue(match.shared_interest_available())
        ProfileAnswer.objects.filter(user=self.sam).update(is_private=True)
        self.assertFalse(match.shared_interest_available())

    def test_dashboard_shows_hint_but_never_the_interest(self):
        # A match leaves the dashboard once the next drop starts, so the page is opened the day
        # after DROP on a fixed clock. On the real clock this test passes or fails by the calendar.
        next_day = datetime(DROP.year, DROP.month, DROP.day, 17, tzinfo=timezone.utc) + timedelta(days=1)
        with patch("django.utils.timezone.now", return_value=next_day):
            run_drop(DROP)
            self.client.force_login(self.alex)
            response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "Sam")
        self.assertContains(response, Match.objects.get().hint.split(".")[0])
        self.assertNotContains(response, "film camera repair")
        self.assertNotContains(response, "film-camera-repair")

    def test_model_writes_the_hint_when_available_and_unsafe_output_falls_back(self):
        def model(system, user, schema_name, schema, **kwargs):
            return {"hints": [{"slug": "film-camera-repair", "hint": "You both rescue old machines that still click.",
                               "activity": "Bring one you fixed."}]}
        with override_settings(OPENROUTER_API_KEY="test-key"), patch("matching.llm.complete_json", model):
            run_drop(DROP)
        match = Match.objects.get()
        self.assertEqual((match.hint_source, match.hint), ("llm", "You both rescue old machines that still click."))

    def test_leaky_model_hint_is_replaced_by_the_neutral_line(self):
        def leaky(*a, **k):
            return {"hints": [{"slug": "film-camera-repair", "hint": "You both repair film cameras.", "activity": "x"}]}
        with override_settings(OPENROUTER_API_KEY="test-key"), patch("matching.llm.complete_json", leaky):
            run_drop(DROP)
        match = Match.objects.get()
        self.assertEqual((match.hint_source, match.hint), ("fallback", hints.FALLBACK_HINT))

    def test_leaky_model_hint_gets_a_second_try_before_falling_back(self):
        replies = iter([
            {"hints": [{"slug": "film-camera-repair", "hint": "You both repair film cameras.", "activity": "Bring one you fixed."}]},
            {"hints": [{"slug": "film-camera-repair", "hint": "You both rescue old machines that still click.", "activity": "y"}]},
        ])
        with override_settings(OPENROUTER_API_KEY="test-key"), patch("matching.llm.complete_json", lambda *a, **k: next(replies)):
            run_drop(DROP)
        match = Match.objects.get()
        self.assertEqual((match.hint_source, match.hint, match.suggested_activity),
                         ("llm", "You both rescue old machines that still click.", "Bring one you fixed."))


@override_settings(OPENROUTER_API_KEY="", SMALL_WORLD_TAG_ON_SAVE=False)
class OrganizerPageTests(PipelineMixin, TestCase):
    def publish(self, preview_page):
        """Press Publish on a preview page, sending what its form holds."""
        token = re.search(r'name="preview" value="([^"]*)"', preview_page.content.decode()).group(1)
        return self.client.post(reverse("staff-drops"), {
            "drop_date": DROP.isoformat(), "action": "publish", "preview": token}, follow=True)

    def setUp(self):
        self.student("alex", [("niche_topic", "cameras", "film-camera-repair", False)])
        self.student("sam", [("weekend", "cameras too", "film-camera-repair", False)])
        self.staff = User.objects.create_user(username="organizer", is_staff=True)
        self.clock = patch("matching.views.upcoming_drop")
        self.clock.start().return_value.date.return_value = DROP
        self.addCleanup(self.clock.stop)

    def test_only_staff_may_see_or_run_matching(self):
        self.assertEqual(self.client.get(reverse("staff-drops")).status_code, 302)
        self.client.force_login(User.objects.get(username="alex"))
        self.assertEqual(self.client.get(reverse("staff-drops")).status_code, 403)
        self.assertEqual(self.client.post(reverse("staff-drops"), {"drop_date": DROP.isoformat()}).status_code, 403)
        self.assertFalse(DropRun.objects.exists())

    def test_staff_previews_then_publishes(self):
        Tag.objects.filter(slug="film-camera-repair").update(is_broad=True)
        alex = User.objects.get(username="alex")
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse("staff-drops")), "Preview this week’s matching")

        response = self.client.post(reverse("staff-drops"), {"drop_date": DROP.isoformat()}, follow=True)
        self.assertContains(response, "Preview ready: 1 pair for")
        self.assertContains(response, "This is a preview. Nothing is published yet.")
        self.assertContains(response, "Publish these 1 pair")
        self.assertContains(response, "film camera repair")
        self.assertContains(response, "broad interest")
        self.assertContains(response, hints.FALLBACK_HINT)  # no model here, so the hint they would see
        self.assertEqual(Match.objects.published().count(), 0)
        self.assertEqual(current_match_state(alex), ("waiting", None))
        self.assertContains(self.client.get(reverse("staff-drops")), "Open the preview")

        response = self.publish(response)
        self.assertContains(response, "Published 1 pair for")
        self.assertNotContains(response, "This is a preview")
        self.assertEqual(current_match_state(alex)[0], "matched")

        for action in ("preview", "recompute", "publish"):
            again = self.client.post(reverse("staff-drops"), {"drop_date": DROP.isoformat(), "action": action},
                                     follow=True)
            self.assertContains(again, "already published")
        self.assertEqual(Match.objects.count(), 1)
        self.assertIsNotNone(Match.objects.get().published_at)

    def test_recompute_chooses_again_and_publish_needs_a_preview(self):
        self.client.force_login(self.staff)
        url, detail = reverse("staff-drops"), reverse("staff-drop-detail", kwargs={"drop_date": DROP.isoformat()})
        response = self.client.post(url, {"drop_date": DROP.isoformat(), "action": "publish"}, follow=True)
        self.assertContains(response, "Preview the drop first")
        self.assertFalse(DropRun.objects.exists())

        self.client.post(url, {"drop_date": DROP.isoformat(), "action": "preview"})
        first = Match.objects.get()
        # Two more people join. The stored preview stays as it was and says so.
        self.student("kim", [("niche_topic", "maps", "old-subway-maps", False)])
        self.student("lee", [("collect", "maps too", "old-subway-maps", False)])
        self.assertContains(self.client.get(detail), "The sign-up list changed since this preview was made (2 then, 4 now)")
        self.assertEqual(Match.objects.count(), 1)

        response = self.client.post(url, {"drop_date": DROP.isoformat(), "action": "recompute"}, follow=True)
        self.assertContains(response, "Preview ready: 2 pairs for")
        self.assertNotContains(response, "The sign-up list changed")
        self.assertEqual(Match.objects.count(), 2)
        self.assertFalse(Match.objects.filter(pk=first.pk).exists())
        self.assertEqual(Match.objects.published().count(), 0)
        self.assertEqual(self.client.post(url, {"drop_date": DROP.isoformat(), "action": "delete"}).status_code, 404)

    def test_publish_only_publishes_the_preview_that_was_on_screen(self):
        self.client.force_login(self.staff)
        url = reverse("staff-drops")
        first_page = self.client.post(url, {"drop_date": DROP.isoformat(), "action": "preview"}, follow=True)
        # Meanwhile two more people join and the drop is recomputed, say in another tab.
        self.student("kim", [("niche_topic", "maps", "old-subway-maps", False)])
        self.student("lee", [("collect", "maps too", "old-subway-maps", False)])
        second_page = self.client.post(url, {"drop_date": DROP.isoformat(), "action": "recompute"}, follow=True)

        stale = self.publish(first_page)  # the old tab still says "Publish these 1 pair"
        self.assertContains(stale, "The preview changed while this page was open, so nothing was published")
        self.assertContains(stale, "Publish these 2 pairs")
        missing = self.client.post(url, {"drop_date": DROP.isoformat(), "action": "publish"}, follow=True)
        self.assertContains(missing, "nothing was published")
        self.assertEqual(Match.objects.published().count(), 0)
        self.assertEqual(DropRun.objects.get().status, "pending")

        self.assertContains(self.publish(second_page), "Published 2 pairs for")
        self.assertEqual(Match.objects.published().count(), 2)

    def test_preview_lists_who_has_no_match_and_what_is_untagged(self):
        self.student("alone", [("niche_topic", "kites", "kites", False)])
        waiting = self.student("waiting", [])
        ProfileAnswer.objects.create(user=waiting, question_key="weekend", answer="something new",
                                     privacy_policy_version=V2_POLICY)
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse("staff-drops")), "1 answer from 1 person is waiting to be tagged")
        response = self.client.post(reverse("staff-drops"), {"drop_date": DROP.isoformat()}, follow=True)
        self.assertContains(response, "1 answer from 1 person could not be tagged and is left out")
        self.assertContains(response, diagnostics.REASONS["no_overlap"])
        self.assertContains(response, diagnostics.REASONS["not_tagged"])
        self.assertContains(response, "1 pair would get the generic hint")
        # Once published, the page goes back to the plain list of names.
        response = self.publish(response)
        self.assertNotContains(response, diagnostics.REASONS["no_overlap"])
        self.assertContains(response, "Alone, Waiting")

    def test_bad_or_empty_drop_dates(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.post(reverse("staff-drops"), {"drop_date": "nope"}).status_code, 404)
        self.client.post(reverse("staff-drops"), {"drop_date": "2030-01-02"})
        self.assertFalse(DropRun.objects.exists())


@override_settings(OPENROUTER_API_KEY="", SMALL_WORLD_TAG_ON_SAVE=False)
class DiagnosticsTests(PipelineMixin, TestCase):
    def test_every_reason_for_having_no_match(self):
        two_tags = [("niche_topic", "maps", "old-subway-maps", False), ("collect", "charts", "sea-charts", False)]
        self.student("p1", two_tags)
        self.student("p2", two_tags)
        self.student("outcompeted", [("niche_topic", "maps", "old-subway-maps", False)])
        knows = self.student("excluded", [("niche_topic", "tea", "tea", False)])
        self.student("excluded2", [("niche_topic", "tea", "tea", False)])
        KnownClassmate.objects.create(user=knows, email="excluded2@yale.edu")
        self.student("alone", [("niche_topic", "kites", "kites", False)])
        self.student("hidden", [("collect", "pens", "fountain-pens", True)])
        self.student("blank", [])
        pending = self.student("pending", [])
        ProfileAnswer.objects.create(user=pending, question_key="weekend", answer="something new",
                                     privacy_policy_version=V2_POLICY)
        dull = self.student("dull", [])
        answer = ProfileAnswer.objects.create(user=dull, question_key="weekend", answer="not much",
                                              privacy_policy_version=V2_POLICY)
        AnswerTagging.objects.create(answer=answer, text_hash=text_hash("not much"), source="llm")

        run = prepare_drop(DROP, use_llm=False)
        paired = {user for match in run.matches.all() for user in (match.student_a_id, match.student_b_id)}
        self.assertEqual(paired, set(User.objects.filter(username__in=["p1", "p2"]).values_list("pk", flat=True)))
        found = {row["user"].username: row["reason"] for row in diagnostics.explain_unmatched(DROP, paired)}
        self.assertEqual(found, {
            "outcompeted": "outcompeted", "excluded": "only_excluded", "excluded2": "only_excluded",
            "alone": "no_overlap", "hidden": "private_only", "blank": "no_answers",
            "pending": "not_tagged", "dull": "no_interest",
        })
        everyone = list(User.objects.values_list("pk", flat=True))
        self.assertEqual(diagnostics.pending_summary(everyone), (1, 1))
        self.assertEqual(diagnostics.explain_unmatched(DROP, everyone), [])


@override_settings(OPENROUTER_API_KEY="", SMALL_WORLD_TAG_ON_SAVE=False)
class SeedAndExportTests(TestCase):
    def test_seed_twice_then_match_the_demo_pair(self):
        env = {"GRADER_PASSWORD": "grader-pass", "ORGANIZER_PASSWORD": "organizer-pass",
               "DEMO_PASSWORD": "demo-pass", "SEED_DEMO_DATA": "1"}
        with patch.dict(os.environ, env), patch("matching.demo.upcoming_drop") as clock:
            clock.return_value.date.return_value = DROP
            call_command("seed", stdout=StringIO())
            users, answers, tags = User.objects.count(), ProfileAnswer.objects.count(), AnswerTag.objects.count()
            call_command("seed", stdout=StringIO())
        self.assertEqual((User.objects.count(), ProfileAnswer.objects.count(), AnswerTag.objects.count()),
                         (users, answers, tags))
        self.assertEqual(users, 200 + 8 + 2)
        self.assertTrue(User.objects.get(username="organizer").is_staff)
        self.assertFalse(User.objects.get(username="grader").is_staff)
        self.assertTrue(self.client.login(username="demo-alex", password="demo-pass"))

        run_drop(DROP)
        pairs = {frozenset((m.student_a.username, m.student_b.username)) for m in
                 Match.objects.select_related("student_a", "student_b")}
        self.assertIn(frozenset(("demo-alex", "demo-sam")), pairs)
        self.assertIn(frozenset(("demo-tess", "demo-nora")), pairs)
        lego_match = Match.objects.get(
            student_a__username__in=["demo-tess", "demo-nora"],
            student_b__username__in=["demo-tess", "demo-nora"],
        )
        self.assertEqual(lego_match.shared_tag.slug, "lego-building-pair")
        self.assertEqual(
            lego_match.hint,
            "You both still hear the sound of a thousand small pieces being stirred in a bin.",
        )
        self.assertEqual(
            lego_match.suggested_activity,
            "Make something tiny in ten minutes and guess what the other made.",
        )
        self.assertEqual(lego_match.score_breakdown["shared_public"], 1)
        self.assertEqual(lego_match.score_breakdown["shared_private"], 0)
        self.assertIn("different_school", lego_match.score_breakdown["multipliers"])
        robin = User.objects.get(username="demo-robin")
        self.assertEqual(current_match_state(robin), ("no_match", None))  # every answer is private

        next_drop = date(2026, 12, 9)
        with patch.dict(os.environ, env), patch("matching.demo.upcoming_drop") as clock:
            clock.return_value.date.return_value = next_drop
            call_command("seed", stdout=StringIO())
        self.assertEqual(
            set(WeeklyOptIn.objects.filter(drop_date=next_drop, student__username__startswith="demo-")
                .values_list("student__username", flat=True)),
            {
                "demo-alex", "demo-sam", "demo-jamie", "demo-robin",
                "demo-tess", "demo-nora", "demo-ines", "demo-nina",
            },
        )

        out = StringIO()
        with patch("sys.stdout", out):
            call_command("export_matches", DROP.isoformat())
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[0], "match_id,drop_date,student_a_id,student_b_id,shared_tag_id,hint,published_at_utc,algorithm_version")
        self.assertEqual(len(lines) - 1, Match.objects.count())

    def test_seed_renames_questionnaire_accounts_without_replacing_answers(self):
        ines = User.objects.create_user(
            username="ines@example.com",
            email="ines@example.com",
            first_name="Ines Brooks",
            password="old-password",
        )
        nina = User.objects.create_user(
            username="nina@example.com",
            email="nina@example.com",
            first_name="Nina Novak",
            password="old-password",
        )
        StudentProfile.objects.create(user=ines, school="law", class_year="2028")
        StudentProfile.objects.create(user=nina, school="art", class_year="2029")
        ines_answer = ProfileAnswer.objects.create(
            user=ines, question_key="weekend", answer="Restoring an old typewriter"
        )
        nina_answer = ProfileAnswer.objects.create(
            user=nina, question_key="childhood", answer="Building elaborate Lego cities"
        )
        env = {"GRADER_PASSWORD": "grader-pass", "ORGANIZER_PASSWORD": "organizer-pass",
               "DEMO_PASSWORD": "demo-pass", "SEED_DEMO_DATA": "1"}
        with patch.dict(os.environ, env), patch("matching.demo.upcoming_drop") as clock:
            clock.return_value.date.return_value = DROP
            call_command("seed", stdout=StringIO())

        ines.refresh_from_db()
        nina.refresh_from_db()
        self.assertEqual((ines.username, ines.email, ines.first_name), ("demo-ines", "ines@example.com", "Ines Brooks"))
        self.assertEqual((nina.username, nina.email, nina.first_name), ("demo-nina", "nina@example.com", "Nina Novak"))
        self.assertTrue(ines.check_password("demo-pass"))
        self.assertTrue(nina.check_password("demo-pass"))
        self.assertEqual(ines.profile_answers.get().pk, ines_answer.pk)
        self.assertEqual(nina.profile_answers.get().pk, nina_answer.pk)
        self.assertEqual(ines.student_profile.school, "law")
        self.assertEqual(nina.student_profile.school, "art")

    def test_seed_replaces_empty_named_login_with_existing_questionnaire_account(self):
        env = {"GRADER_PASSWORD": "grader-pass", "ORGANIZER_PASSWORD": "organizer-pass",
               "DEMO_PASSWORD": "demo-pass", "SEED_DEMO_DATA": "1"}
        with patch.dict(os.environ, env), patch("matching.demo.upcoming_drop") as clock:
            clock.return_value.date.return_value = DROP
            call_command("seed", stdout=StringIO())
            placeholder = User.objects.get(username="demo-ines")

            ines = User.objects.create_user(
                username="ines@example.com",
                email="ines@example.com",
                first_name="Ines",
                last_name="Brooks",
                password="old-password",
            )
            StudentProfile.objects.create(user=ines, school="law", class_year="2028")
            ProfileAnswer.objects.create(
                user=ines, question_key="weekend", answer="Restoring an old typewriter"
            )
            ProfileAnswer.objects.create(
                user=ines, question_key="childhood", answer="Collecting antique postcards"
            )
            WeeklyOptIn.objects.create(drop_date=DROP, student=ines)
            call_command("seed", stdout=StringIO())

        ines.refresh_from_db()
        self.assertFalse(User.objects.filter(pk=placeholder.pk).exists())
        self.assertEqual(ines.username, "demo-ines")
        self.assertEqual(ines.email, "ines@example.com")
        self.assertTrue(ines.check_password("demo-pass"))
        self.assertEqual(ines.student_profile.school, "law")
        self.assertEqual(ines.student_profile.class_year, "2028")
        self.assertCountEqual(QuestionnaireBackend().load(ines)["answers"], [
            {"question_key": "weekend", "text": "Restoring an old typewriter", "is_private": False},
            {"question_key": "childhood", "text": "Collecting antique postcards", "is_private": False},
        ])
        self.assertTrue(WeeklyOptIn.objects.filter(drop_date=DROP, student=ines).exists())


class EvaluationHarnessTests(SimpleTestCase):
    def test_cases_file_is_well_formed(self):
        cases = load_cases()
        self.assertGreaterEqual(len(cases["same"]), 10)
        self.assertTrue(all({"a", "b"} <= set(c) for c in cases["same"] + cases["different"]))
        self.assertTrue(cases["no_tags"] and cases["keep"])
        self.assertFalse(set(cases["no_tags"]) & set(cases["keep"]))

    def test_harness_scores_a_perfect_and_a_careless_model(self):
        cases = {"same": [{"a": "repair film cameras", "b": "restore analog cameras"}],
                 "different": [{"a": "subway maps", "b": "sea charts"}],
                 "no_tags": ["nothing really"],
                 "keep": ["depression glass"],
                 "broad": ["music"],
                 "specific": ["tennis"]}

        def perfect(system, user, *a, **k):
            import json
            sent = json.loads(user)
            text = sent["answers"][0]["text"]
            known = {t["slug"] for t in sent["existing_tags"]}
            table = {"repair film cameras": "film camera repair", "restore analog cameras": "film camera repair",
                     "subway maps": "subway maps", "sea charts": "sea charts",
                     "depression glass": "depression glass", "music": "music", "tennis": "tennis"}
            if text not in table:
                return {"answers": [{"question_key": "niche_topic", "tags": []}]}
            slug = table[text].replace(" ", "-")
            return {"answers": [{"question_key": "niche_topic", "tags": [
                tag(text, table[text], existing=slug if slug in known else "",
                    breadth="broad" if text == "music" else "specific")]}]}

        results, score = run_eval(cases, complete=perfect)
        self.assertEqual(score, 1.0, results)

        def careless(system, user, *a, **k):
            import json
            text = json.loads(user)["answers"][0]["text"]
            return {"answers": [{"question_key": "niche_topic", "tags": [tag(text, text)]}]}

        results, score = run_eval(cases, complete=careless)
        self.assertEqual([r["passed"] for r in results], [False, True, False, True, False, True])

        def overcautious(system, user, *a, **k):
            return {"answers": [{"question_key": "niche_topic", "tags": []}]}

        results, score = run_eval(cases, complete=overcautious)
        self.assertEqual([r["passed"] for r in results], [False, False, True, False, False, False])

    def test_model_errors_count_as_failures_not_crashes(self):
        def broken(*a, **k):
            raise llm.LLMError("down")
        results, score = run_eval({"same": [{"a": "x", "b": "y"}]}, complete=broken)
        self.assertEqual(score, 0.0)
        results, score = run_hint_eval(["tennis"], complete=broken)
        self.assertEqual((score, results[0]["passed"], results[0]["first_try"]), (0.0, False, False))

    def test_hint_labels_file_is_well_formed(self):
        labels = load_hint_labels()
        self.assertGreaterEqual(len(labels), 20)
        self.assertEqual(len(labels), len(set(labels)))

    def test_hint_harness_tells_clean_retried_and_leaky_hints_apart(self):
        clean = {"hint": "You both chase a fuzzy yellow ball.", "activity": "Hit a few balls."}
        leaky = {"hint": "You both love tennis.", "activity": "Play tennis."}

        def model(*replies):
            queue = iter(replies)
            return lambda *a, **k: {"hints": [{"slug": "tennis", **next(queue)}]}

        results, score = run_hint_eval(["tennis"], complete=model(clean))
        self.assertEqual((score, results[0]["passed"], results[0]["first_try"]), (1.0, True, True))
        results, score = run_hint_eval(["tennis"], complete=model(leaky, clean))
        self.assertEqual((score, results[0]["passed"], results[0]["first_try"]), (1.0, True, False))
        results, score = run_hint_eval(["tennis"], complete=model(leaky, leaky))
        self.assertEqual((score, results[0]["passed"], results[0]["hint"]), (0.0, False, ""))
        # A model-written hint with the neutral activity is not a full pass.
        results, score = run_hint_eval(["tennis"], complete=model({**clean, "activity": "Play tennis."},
                                                               {**clean, "activity": "Play tennis."}))
        self.assertEqual((score, results[0]["hint"], results[0]["activity"]),
                         (0.0, clean["hint"], hints.FALLBACK_ACTIVITY))


class LLMClientTests(SimpleTestCase):
    @override_settings(OPENROUTER_API_KEY="")
    def test_no_key_means_no_request(self):
        with patch("matching.llm.requests.post") as post, self.assertRaises(llm.LLMError):
            llm.complete_json("s", "u", "n", {})
        post.assert_not_called()

    @override_settings(OPENROUTER_API_KEY="test-key")
    def test_bad_responses_become_llm_errors_without_leaking_the_key(self):
        import requests

        class Response:
            def __init__(self, body, status=200):
                self.body, self.status_code = body, status

            def raise_for_status(self):
                if self.status_code >= 400:
                    raise requests.HTTPError(response=self)

            def json(self):
                return self.body

        for response in (Response({}, 402), Response({"choices": []}),
                         Response({"choices": [{"finish_reason": "length", "message": {"content": "{}"}}]}),
                         Response({"choices": [{"finish_reason": "stop", "message": {"content": "not json"}}]})):
            with patch("matching.llm.requests.post", return_value=response):
                with self.assertRaises(llm.LLMError) as caught:
                    llm.complete_json("s", "u", "n", {})
                self.assertNotIn("test-key", str(caught.exception))
        good = Response({"choices": [{"finish_reason": "stop", "message": {"content": '{"ok": true}'}}]})
        with patch("matching.llm.requests.post", return_value=good) as post:
            self.assertEqual(llm.complete_json("s", "u", "n", {}), {"ok": True})
        sent = post.call_args.kwargs["json"]
        self.assertEqual(sent["response_format"]["type"], "json_schema")
        self.assertEqual(sent["provider"], {"require_parameters": True, "zdr": True})


class LegacyBroadTagMigrationTests(TransactionTestCase):
    migrate_from = [("matching", "0001_initial")]
    migrate_to = [("matching", "0002_tag_is_broad")]

    def setUp(self):
        super().setUp()
        self.addCleanup(self.restore_migrations)
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old_apps = executor.loader.project_state(self.migrate_from).apps
        historical_tag = old_apps.get_model("matching", "Tag")
        historical_tag.objects.create(slug="music", label="Music")
        historical_tag.objects.create(slug="film-camera-repair", label="Film camera repair")

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        new_apps = executor.loader.project_state(self.migrate_to).apps
        self.tag_model = new_apps.get_model("matching", "Tag")

    def restore_migrations(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_known_legacy_broad_tags_are_backfilled_only(self):
        self.assertTrue(self.tag_model.objects.get(slug="music").is_broad)
        self.assertFalse(self.tag_model.objects.get(slug="film-camera-repair").is_broad)
