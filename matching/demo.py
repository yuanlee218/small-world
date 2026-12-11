"""Build the fictional demo community. Called by `manage.py seed`.

Never calls the LLM: tags and hints come from demo_catalog.py. Safe to run on
every start. It creates the community once, then only keeps the fictional
students signed up for the upcoming drop so there is always a pool to match.
"""

import random

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from .demo_interactions import DEMO_GROUP
from django.core.management.base import CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from accounts.models import V2_POLICY, KnownClassmate, ProfileAnswer, StudentProfile
from accounts.questionnaire import SCHOOL_CHOICES, question_bank
from accounts.questionnaire_backend import resolve_known_classmates
from drops.models import WeeklyOptIn
from drops.views import upcoming_drop

from .demo_catalog import CATALOG, FILM_CAMERA_REPAIR, LEGO_BUILDING_PAIR, FIRST_NAMES, LAST_NAMES
from .models import AnswerTag, AnswerTagging, Tag, text_hash

PREFIX = "sw-demo-"
COMMUNITY_SIZE = 200
OPT_IN_SHARE = 0.75
PRIVATE_SHARE = 0.12

# Named accounts provide stable pairs for staging acceptance flows.
# (username, first name, last name, [(question_key, text, is_private, tag slug)], known emails, school)
NAMED_ACCOUNTS = [
    ("demo-alex", "Alex", "Chen",
     [("niche_topic", "I repair old film cameras.", False, "film-camera-repair"),
      ("collect", "Rare fountain pens and far too much ink", True, "fountain-pens")], [], "management"),
    ("demo-sam", "Sam", "Rivera",
     [("weekend", "On weekends I restore vintage analog cameras.", False, "film-camera-repair"),
      ("collect", "Fountain pens, mostly ones I cannot afford", True, "fountain-pens")], [], "management"),
    ("demo-jamie", "Jamie", "Park",
     [("teach", "How to keep a sourdough starter alive", False, "sourdough-baking"),
      ("learn", "Tennis, I never learned to serve properly", False, "tennis")],
     ["demo-alex@yale.edu"], "management"),
    ("demo-robin", "Robin", "Lee",
     [("collect", "I collect rare fountain pens.", True, "fountain-pens"),
      ("replay", "The Office, start to finish, again", True, "the-office-tv-show")], [], "management"),
    ("demo-tess", "Tess", "Tanaka",
     [("childhood", "Lego, entire cities on my bedroom floor", False, "lego-building-pair")], [], "management"),
    ("demo-nora", "Nora", "Reyes",
     [("weekend", "Building a Lego set start to finish in one sitting", False, "lego-building-pair")], [], "law"),
    ("demo-ines", "Ines", "Brooks", [], [], "management"),
    ("demo-nina", "Nina", "Novak", [], [], "management"),
]


def _ensure_tags():
    rows = [entry[:5] for entry in CATALOG] + [FILM_CAMERA_REPAIR, LEGO_BUILDING_PAIR]
    existing = set(Tag.objects.filter(slug__in=[r[0] for r in rows]).values_list("slug", flat=True))
    Tag.objects.bulk_create(
        Tag(slug=slug, label=label, theme=theme, hint=hint, activity=activity, hint_source="seed")
        for slug, label, theme, hint, activity in rows if slug not in existing
    )
    return {tag.slug: tag for tag in Tag.objects.filter(slug__in=[r[0] for r in rows])}


def _store_answers(user, answers, tags, prompts):
    """answers: [(question_key, text, is_private, slug)]"""
    for key, text, is_private, slug in answers:
        answer = ProfileAnswer.objects.create(
            user=user, question_key=key, answer=text, is_private=is_private,
            prompt=prompts.get(key, "")[:200], privacy_policy_version=V2_POLICY,
        )
        AnswerTagging.objects.create(answer=answer, text_hash=text_hash(text), source="seed")
        AnswerTag.objects.create(answer=answer, tag=tags[slug], raw_tag=text[:200])


def _plan_community(rng, keys):
    """Decide every fictional student's profile and answers, deterministically."""
    schools = [code for code, _ in SCHOOL_CHOICES]
    school_weights = [6 if code == "management" else 1 for code in schools]
    years = ["2026", "2027", "2028", "2029"]
    weights = [1 / (rank + 1) ** 0.8 for rank in range(len(CATALOG))]
    people = []
    for number in range(1, COMMUNITY_SIZE + 1):
        wanted = rng.choice([2, 2, 3, 3, 4])
        answers, used_keys, used_slugs = [], set(), set()
        for _ in range(40):
            if len(answers) == wanted:
                break
            slug, _, _, _, _, phrasings = rng.choices(CATALOG, weights=weights)[0]
            free = [k for k in phrasings if k in keys and k not in used_keys]
            if slug in used_slugs or not free:
                continue
            key = rng.choice(free)
            # The first answer stays public so most students can be matched.
            private = bool(answers) and rng.random() < PRIVATE_SHARE
            answers.append((key, rng.choice(phrasings[key]), private, slug))
            used_keys.add(key)
            used_slugs.add(slug)
        people.append({
            "username": f"{PREFIX}{number:03d}",
            "first_name": rng.choice(FIRST_NAMES),
            "last_name": rng.choice(LAST_NAMES),
            "school": rng.choices(schools, weights=school_weights)[0],
            "class_year": rng.choice(years),
            "answers": answers,
        })
    return people


@transaction.atomic
def _create_community(tags, prompts):
    User = get_user_model()
    rng = random.Random(656)
    people = _plan_community(rng, set(prompts))
    User.objects.bulk_create(
        User(username=p["username"], first_name=p["first_name"], last_name=p["last_name"],
             email=f"{p['username']}@yale.edu", password=make_password(None))
        for p in people
    )
    users = {u.username: u for u in User.objects.filter(username__startswith=PREFIX)}
    group, _ = Group.objects.get_or_create(name=DEMO_GROUP)
    group.user_set.add(*users.values())
    StudentProfile.objects.bulk_create(
        StudentProfile(user=users[p["username"]], school=p["school"], class_year=p["class_year"],
                       privacy_policy_version=V2_POLICY, privacy_accepted_at=timezone.now())
        for p in people
    )
    answers = ProfileAnswer.objects.bulk_create(
        ProfileAnswer(user=users[p["username"]], question_key=key, answer=text, is_private=private,
                      prompt=prompts.get(key, "")[:200], privacy_policy_version=V2_POLICY)
        for p in people for key, text, private, _ in p["answers"]
    )
    slugs = [slug for p in people for _, _, _, slug in p["answers"]]
    AnswerTagging.objects.bulk_create(
        AnswerTagging(answer=a, text_hash=text_hash(a.answer), source="seed") for a in answers
    )
    AnswerTag.objects.bulk_create(
        AnswerTag(answer=a, tag=tags[slug], raw_tag=a.answer[:200]) for a, slug in zip(answers, slugs)
    )
    # A third of the students already know one to three classmates.
    usernames = [p["username"] for p in people]
    known = []
    for username in usernames:
        if rng.random() < 0.33:
            for other in rng.sample(usernames, rng.randint(1, 3)):
                if other != username:
                    known.append(KnownClassmate(user=users[username], email=f"{other}@yale.edu"))
    KnownClassmate.objects.bulk_create(known, ignore_conflicts=True)


@transaction.atomic
def _create_named_accounts(tags, prompts, password, drop_date):
    User = get_user_model()
    for username, first, last, answers, known, school in NAMED_ACCOUNTS:
        user = User.objects.filter(username=username).first()
        created = user is None
        if username in {"demo-ines", "demo-nina"}:
            display_name = f"{first} {last}"
            candidates = User.objects.filter(
                Q(first_name__iexact=display_name)
                | Q(first_name__iexact=first, last_name__iexact=last)
            ).exclude(username__startswith=PREFIX).exclude(username=username)
            if candidates.count() > 1:
                raise CommandError(f"Multiple existing accounts match {display_name}; refusing to rename either.")
            candidate = candidates.first()
            if candidate is not None and (user is None or candidate.pk != user.pk):
                if user is not None:
                    if user.profile_answers.exclude(answer="").exists():
                        raise CommandError(
                            f"Both {username} and {display_name} have answers; refusing to merge their accounts."
                        )
                    from matching.models import Match

                    if Match.objects.filter(Q(student_a=user) | Q(student_b=user)).exists():
                        raise CommandError(
                            f"{username} already has match history; refusing to replace that account."
                        )
                    if KnownClassmate.objects.filter(user=user).exists():
                        raise CommandError(
                            f"{username} has saved classmates; refusing to replace that account."
                        )
                    WeeklyOptIn.objects.get_or_create(
                        drop_date=drop_date, student=candidate
                    )
                    KnownClassmate.objects.filter(known_user=user).update(known_user=candidate)
                    user.delete()
                candidate.username = username
                candidate.save(update_fields=["username"])
                user, created = candidate, False
        if user is None:
            user = User.objects.create_user(
                username=username,
                email=f"{username}@yale.edu",
                first_name=first,
                last_name=last,
            )
        if password and not user.check_password(password):
            user.set_password(password)
            user.save(update_fields=["password"])
        elif created and not password:
            user.set_unusable_password()
            user.save(update_fields=["password"])
        # Only new seed-created identities receive simulator privileges.
        if created:
            group, _ = Group.objects.get_or_create(name=DEMO_GROUP)
            user.groups.add(group)
        WeeklyOptIn.objects.get_or_create(drop_date=drop_date, student=user)
        if not created:
            continue  # never overwrite what someone did with a demo account
        StudentProfile.objects.create(
            user=user, school=school, class_year="2027",
            privacy_policy_version=V2_POLICY, privacy_accepted_at=timezone.now(),
        )
        _store_answers(user, answers, tags, prompts)
        KnownClassmate.objects.bulk_create(KnownClassmate(user=user, email=email) for email in known)


def mark_seeded_demo_users():
    """Upgrade original seed identities; never trust a user-chosen prefix alone."""
    User = get_user_model()
    candidates = User.objects.filter(
        Q(username__startswith=PREFIX) | Q(username__in=[row[0] for row in NAMED_ACCOUNTS])
    ).prefetch_related("profile_answers__tagging")
    trusted = []
    for user in candidates:
        answers = list(user.profile_answers.all())
        if answers and all(hasattr(a, "tagging") and a.tagging.source == "seed"
                           and a.tagging.is_current() for a in answers):
            trusted.append(user)
    group, _ = Group.objects.get_or_create(name=DEMO_GROUP)
    group.user_set.add(*trusted)
    return len(trusted)


def seed_demo(password=""):
    """Create the demo community if missing. Returns a short summary string."""
    User = get_user_model()
    prompts = {key: label for key, label, _ in question_bank()}
    tags = _ensure_tags()
    drop_date = upcoming_drop(timezone.now()).date()

    created = not User.objects.filter(username__startswith=PREFIX).exists()
    if created:
        _create_community(tags, prompts)
    _create_named_accounts(tags, prompts, password, drop_date)
    resolve_known_classmates()
    mark_seeded_demo_users()

    # Keep a pool for the upcoming drop: the same 75% of fictional students
    # for a given week, a different 75% the next week.
    members = list(User.objects.filter(username__startswith=PREFIX).order_by("username"))
    rng = random.Random(f"opt-in-{drop_date.isoformat()}")
    joining = [u for u in members if rng.random() < OPT_IN_SHARE]
    WeeklyOptIn.objects.bulk_create(
        (WeeklyOptIn(drop_date=drop_date, student=u) for u in joining), ignore_conflicts=True
    )
    return (
        f"{'created' if created else 'kept'} {len(members)} fictional students, "
        f"{len(NAMED_ACCOUNTS)} named demo accounts, {len(joining)} signed up for {drop_date}"
    )
