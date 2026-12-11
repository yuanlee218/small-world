import hashlib
import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from accounts.models import V2_POLICY, ProfileAnswer


def text_hash(text):
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def new_match_id():
    return "m_" + uuid.uuid4().hex[:24]


class Tag(models.Model):
    """One canonical interest. Different wordings share one tag."""

    slug = models.SlugField(max_length=80, unique=True)
    label = models.CharField(max_length=120)
    # A broader category, stored for the optional theme matching switch.
    theme = models.CharField(max_length=80, blank=True)
    # True for a whole field such as "music" or "travel". Few people answer that
    # vaguely, so such a tag looks rare; matching counts it for much less.
    is_broad = models.BooleanField(default=False)
    # The riddle and activity depend only on the tag, so they are written once
    # and reused for every pair that shares it.
    hint = models.TextField(blank=True)
    activity = models.TextField(blank=True)
    hint_source = models.CharField(max_length=20, blank=True)  # llm | seed | fallback
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.slug


class AnswerTagging(models.Model):
    """Records which version of an answer its tags were made from.

    Tags count only while `text_hash` still matches the answer's text, so an
    edited answer is ignored until it has been tagged again.
    """

    answer = models.OneToOneField(ProfileAnswer, on_delete=models.CASCADE, related_name="tagging")
    text_hash = models.CharField(max_length=64)
    source = models.CharField(max_length=20)  # llm | seed
    model = models.CharField(max_length=100, blank=True)
    tagged_at = models.DateTimeField(auto_now=True)

    def is_current(self):
        return self.text_hash == text_hash(self.answer.answer)


class AnswerTag(models.Model):
    answer = models.ForeignKey(ProfileAnswer, on_delete=models.CASCADE, related_name="answer_tags")
    tag = models.ForeignKey(Tag, on_delete=models.CASCADE, related_name="answer_tags")
    raw_tag = models.CharField(max_length=200)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["answer", "tag"], name="unique_tag_per_answer"),
        ]


class DropRun(models.Model):
    """One weekly matching run. `complete` means its matches are published."""

    PENDING = "pending"
    COMPLETE = "complete"

    drop_date = models.DateField(unique=True)
    status = models.CharField(max_length=10, default=PENDING)
    algorithm_version = models.CharField(max_length=40)
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    pool_size = models.PositiveIntegerField(default=0)
    eligible_count = models.PositiveIntegerField(default=0)
    pair_count = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.drop_date} ({self.status})"


class MatchQuerySet(models.QuerySet):
    def published(self):
        return self.filter(published_at__isnull=False)

    def for_user(self, user):
        return self.filter(Q(student_a=user) | Q(student_b=user))


class Match(models.Model):
    """A published pair for one drop. Part 3 adds each person's decisions."""

    SPECIFIC = "specific"
    THEME = "theme"

    public_id = models.CharField(max_length=40, unique=True, default=new_match_id)
    run = models.ForeignKey(DropRun, on_delete=models.CASCADE, related_name="matches")
    drop_date = models.DateField()
    student_a = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    student_b = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=10, default=SPECIFIC)
    shared_tag = models.ForeignKey(Tag, on_delete=models.PROTECT, null=True, blank=True, related_name="matches")
    shared_theme = models.CharField(max_length=80, blank=True)
    is_complementary = models.BooleanField(default=False)
    score = models.FloatField()
    score_breakdown = models.JSONField(default=dict)
    hint = models.TextField(blank=True)
    suggested_activity = models.TextField(blank=True)
    hint_source = models.CharField(max_length=20, blank=True)
    algorithm_version = models.CharField(max_length=40)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    accepted_a_at = models.DateTimeField(null=True, blank=True)
    accepted_b_at = models.DateTimeField(null=True, blank=True)
    met_a_at = models.DateTimeField(null=True, blank=True)
    met_b_at = models.DateTimeField(null=True, blank=True)
    skipped_a_at = models.DateTimeField(null=True, blank=True)
    skipped_b_at = models.DateTimeField(null=True, blank=True)

    objects = MatchQuerySet.as_manager()

    class Meta:
        constraints = [
            # student_a always has the smaller id, so these two constraints plus
            # the check in services.run_drop give one match per person per week.
            models.CheckConstraint(condition=Q(student_a__lt=F("student_b")), name="match_students_ordered"),
            models.UniqueConstraint(fields=["drop_date", "student_a"], name="unique_match_a_per_drop"),
            models.UniqueConstraint(fields=["drop_date", "student_b"], name="unique_match_b_per_drop"),
        ]

    def __str__(self):
        return f"{self.drop_date}: {self.student_a_id}+{self.student_b_id}"

    def involves(self, user):
        return user.pk in (self.student_a_id, self.student_b_id)

    def partner_of(self, user):
        return self.student_b if user.pk == self.student_a_id else self.student_a

    def _public_raw_tags(self, user):
        """The user's own wording for the shared tag, from answers still public."""
        if not self.shared_tag_id and not self.shared_theme:
            return []
        tags = AnswerTag.objects.filter(
            answer__user=user, answer__is_private=False
        ).exclude(answer__answer="").select_related("answer", "answer__tagging", "tag")
        if self.kind == self.SPECIFIC:
            tags = tags.filter(tag_id=self.shared_tag_id)
        else:
            tags = tags.filter(tag__theme=self.shared_theme)
        return [t.raw_tag for t in tags if hasattr(t.answer, "tagging") and t.answer.tagging.is_current()]

    def shared_interest_available(self):
        """False once either person hid or changed the answer behind the match.

        Part 3 must check this before showing the hint or revealing.
        """
        return bool(self._public_raw_tags(self.student_a)) and bool(self._public_raw_tags(self.student_b))

    def reveal_text(self):
        """The human-readable shared interest. Only for a revealed match."""
        if self.kind == self.SPECIFIC:
            return self.shared_tag.label
        a = self._public_raw_tags(self.student_a)
        b = self._public_raw_tags(self.student_b)
        if a and b:
            return f"{self.shared_theme}: {a[0]} and {b[0]}"
        return self.shared_theme


def eligible_answer_tags():
    """Every tag that may be used right now, with its answer and tag loaded.

    Excludes blank answers, private answers saved under the old policy, and
    answers to questions no longer in the question bank. The caller still has
    to drop rows whose tagging is out of date (see AnswerTagging.is_current).
    """
    from accounts.questionnaire import question_bank

    keys = [key for key, _, _ in question_bank()]
    return (
        AnswerTag.objects.filter(answer__question_key__in=keys)
        .exclude(answer__answer="")
        .filter(Q(answer__is_private=False) | Q(answer__privacy_policy_version=V2_POLICY))
        .select_related("answer", "answer__tagging", "tag")
    )


class DemoChatMessage(models.Model):
    """Messages in an explicitly fictional conversation, never real peer chat."""
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="demo_messages")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    body = models.CharField(max_length=1000)
    automated = models.BooleanField(default=False)
    source = models.CharField(max_length=20, default="user")
    client_id = models.UUIDField(default=uuid.uuid4)
    in_reply_to = models.OneToOneField("self", null=True, blank=True, on_delete=models.CASCADE,
                                    related_name="demo_reply")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]
        constraints = [models.UniqueConstraint(fields=["match", "author", "client_id"],
                                               name="unique_demo_chat_submission")]
