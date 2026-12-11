"""The real questionnaire storage, through the page and directly."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import LEGACY_POLICY, V2_POLICY, KnownClassmate, ProfileAnswer, StudentProfile
from .questionnaire import question_bank
from .questionnaire_backend import QuestionnaireBackend

User = get_user_model()


def payload(**overrides):
    answers = {"niche_topic": ("Vintage film cameras", False), "collect": ("Japanese jazz records", True)}
    answers.update(overrides.pop("answers", {}))
    data = {
        "privacy_policy": V2_POLICY, "school": "management", "class_year": "2027",
        "known_classmates": [],
        "answers": [{"question_key": key, "text": answers.get(key, ("", False))[0],
                     "is_private": answers.get(key, ("", False))[1]} for key, _, _ in question_bank()],
    }
    data.update(overrides)
    return data


@override_settings(SMALL_WORLD_TAG_ON_SAVE=False, OPENROUTER_API_KEY="")
class QuestionnaireBackendTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="student", email="student@yale.edu")
        self.backend = QuestionnaireBackend()

    def test_question_bank_has_teach_then_learn(self):
        keys = [key for key, _, _ in question_bank()]
        self.assertEqual(len(keys), 8)
        self.assertEqual(keys.index("learn"), keys.index("teach") + 1)

    def test_round_trip_edit_and_clear(self):
        self.backend.save(self.user, payload())
        loaded = self.backend.load(self.user)
        self.assertEqual((loaded["school"], loaded["class_year"]), ("management", "2027"))
        self.assertEqual(loaded["answers"], [
            {"question_key": "niche_topic", "text": "Vintage film cameras", "is_private": False},
            {"question_key": "collect", "text": "Japanese jazz records", "is_private": True},
        ])
        self.assertEqual(set(ProfileAnswer.objects.values_list("privacy_policy_version", flat=True)), {V2_POLICY})
        self.assertEqual(StudentProfile.objects.get().privacy_policy_version, V2_POLICY)

        # Blank text clears that question; the others are edited in place.
        self.backend.save(self.user, payload(answers={"collect": ("", True), "teach": ("Film developing", False)}))
        self.assertEqual({a.question_key for a in ProfileAnswer.objects.all()}, {"niche_topic", "teach"})
        self.assertEqual(ProfileAnswer.objects.count(), 2)

    def test_invalid_payloads_are_rejected_and_nothing_is_saved(self):
        bad = [
            payload(school="hogwarts"),
            payload(class_year="soon"),
            payload(privacy_policy=LEGACY_POLICY),
            payload(answers={"niche_topic": ("x" * 201, False)}),
            payload(answers={"collect": ("", False)}),  # only one answer left
            payload(known_classmates=["student@yale.edu"]),
            {**payload(), "user_id": 999},
            {**payload(), "answers": [{"question_key": "made_up", "text": "x", "is_private": False}]},
        ]
        for data in bad:
            with self.subTest(data=str(data)[:60]):
                with self.assertRaises(ValueError):
                    self.backend.save(self.user, data)
        self.assertFalse(ProfileAnswer.objects.exists())
        self.assertFalse(StudentProfile.objects.exists())

    def test_failure_midway_rolls_everything_back(self):
        self.backend.save(self.user, payload())
        with patch("accounts.questionnaire_backend.resolve_known_classmates", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                self.backend.save(self.user, payload(school="law", answers={"niche_topic": ("Changed", False)}))
        self.assertEqual(StudentProfile.objects.get().school, "management")
        self.assertEqual(ProfileAnswer.objects.get(question_key="niche_topic").answer, "Vintage film cameras")

    def test_known_classmates_are_replaced_resolved_and_kept_when_unknown(self):
        friend = User.objects.create_user(username="friend", email="Friend@yale.edu")
        self.backend.save(self.user, payload(known_classmates=["friend@yale.edu", "nobody@yale.edu"]))
        rows = {row.email: row.known_user for row in KnownClassmate.objects.all()}
        self.assertEqual(rows, {"friend@yale.edu": friend, "nobody@yale.edu": None})
        self.assertEqual(self.backend.load(self.user)["known_classmates"], ["friend@yale.edu", "nobody@yale.edu"])
        self.backend.save(self.user, payload(known_classmates=[]))
        self.assertFalse(KnownClassmate.objects.exists())

    def test_legacy_answer_is_preserved_and_stays_excluded_until_resaved(self):
        long_text = "I collect antique transit maps. " * 12  # longer than the new 200 limit
        ProfileAnswer.objects.create(user=self.user, answer=long_text, is_private=True)
        legacy = ProfileAnswer.objects.get()
        self.assertEqual((legacy.question_key, legacy.privacy_policy_version), ("niche_topic", LEGACY_POLICY))
        self.assertEqual(self.backend.load(self.user)["answers"][0]["text"], long_text)
        self.assertFalse(ProfileAnswer.objects.eligible_for_tagging().exists())

        self.backend.save(self.user, payload(answers={"niche_topic": ("Antique transit maps", True)}))
        self.assertEqual(ProfileAnswer.objects.eligible_for_tagging().count(), 2)
        self.assertEqual(ProfileAnswer.objects.eligible_for_matching().count(), 0)  # both are private

    def test_answers_to_retired_questions_are_kept_but_not_shown(self):
        ProfileAnswer.objects.create(user=self.user, question_key="retired", answer="old", privacy_policy_version=V2_POLICY)
        self.backend.save(self.user, payload())
        self.assertTrue(ProfileAnswer.objects.filter(question_key="retired").exists())
        self.assertNotIn("retired", [a["question_key"] for a in self.backend.load(self.user)["answers"]])

    def test_saved_answers_are_tagged_after_commit_when_a_key_is_set(self):
        with override_settings(SMALL_WORLD_TAG_ON_SAVE=True, OPENROUTER_API_KEY="test-key"), \
                patch("matching.tagging.tag_user") as tag_user, self.captureOnCommitCallbacks(execute=True):
            self.backend.save(self.user, payload())
        tag_user.assert_called_once()
        self.assertEqual(tag_user.call_args.args[0], self.user)

    def test_tagging_failure_never_breaks_the_save(self):
        from matching import llm
        with override_settings(SMALL_WORLD_TAG_ON_SAVE=True, OPENROUTER_API_KEY="test-key"), \
                patch("matching.tagging.tag_user", side_effect=llm.LLMError("down")), \
                self.captureOnCommitCallbacks(execute=True):
            self.backend.save(self.user, payload())
        self.assertEqual(ProfileAnswer.objects.count(), 2)


@override_settings(SMALL_WORLD_TAG_ON_SAVE=False, OPENROUTER_API_KEY="")
class QuestionnairePageTests(TestCase):
    """The page talking to the real storage (settings enable it by default)."""

    def setUp(self):
        self.user = User.objects.create_user(username="student", email="student@yale.edu")
        self.client.force_login(self.user)

    def test_page_saves_and_reloads_through_the_real_backend(self):
        response = self.client.post(reverse("questionnaire"), {
            "school": "law", "class_year": "2028", "known_classmates": "friend@yale.edu",
            "answer_teach": "A tennis serve", "answer_learn": "Salsa", "private_learn": "on",
        })
        self.assertRedirects(response, reverse("weekly-drop"))
        from drops.models import WeeklyOptIn
        self.assertFalse(WeeklyOptIn.objects.filter(student=self.user).exists())
        page = self.client.get(reverse("questionnaire"))
        self.assertContains(page, "A tennis serve")
        self.assertContains(page, "Something I&#x27;ve always wanted to learn")
        self.assertTrue(ProfileAnswer.objects.get(question_key="learn").is_private)
        self.assertContains(self.client.get(reverse("dashboard")), "2 answered")

    def test_old_single_answer_post_cannot_overwrite_new_data(self):
        self.client.post(reverse("dashboard"), {"answer": "sneaky overwrite"})
        self.assertFalse(ProfileAnswer.objects.exists())
