"""Fictional demo data: three nonprofits, their events and shifts, and 40 volunteers.

Everything here is invented. The seed is deterministic (fixed random seed, times placed
relative to "now") so a reset always produces the same story: a volunteer with 23 verified
hours toward a 40-hour goal, plus enough history for reports and forecasts.

M9 features have their own story points: signups carry realistic sign-up times (most people
sign up days ahead, some at the last minute) so the fill-curve forecast has history; the two
soonest shifts inside 72 hours are kept thin so they show as at risk; roster people have
home areas and free times for matching; and one food bank shift is also listed on a
community calendar, so duplicate merging has something to merge. The extra random choices
use a second generator (``SEED + 1``) so the original story doesn't shift.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, tzinfo

from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.db.models import (
    AuditLog,
    Base,
    EventOrg,
    Goal,
    HoursEntry,
    Notification,
    Opportunity,
    Organization,
    ReportPreset,
    Role,
    Shift,
    Signup,
    Snapshot,
    Source,
    User,
)
from backend.services import dedupe, ledger

SEED = 2027
DEMO_PROFILE_NAME = "Jamie Rivera"
DEMO_GOAL_HOURS = 40.0


@dataclass(frozen=True)
class _OrgSpec:
    name: str
    email: str
    website: str
    source_type: str
    source_label: str
    category: str
    location: str
    lat: float
    lng: float
    events: tuple[tuple[str, str, list[str], int | None], ...]


ORGS: tuple[_OrgSpec, ...] = (
    _OrgSpec(
        "Maple Street Food Bank",
        "volunteer@maplestreet.example.org",
        "https://maplestreet.example.org",
        "signupgenius_web",
        "Maple Street Food Bank",
        "Food security",
        "412 Maple Street Warehouse",
        40.7128,
        -74.0060,
        (
            (
                "Saturday Pantry Distribution",
                "Hand out groceries to families.",
                ["food", "people"],
                14,
            ),
            ("Winter Coat & Food Drive", "Sort donated coats and cans.", ["food", "sorting"], 12),
            ("Holiday Meal Packing", "Pack holiday meal boxes.", ["food", "sorting"], 12),
            (
                "Mobile Pantry Route",
                "Load and staff the mobile pantry truck.",
                ["food", "outdoor"],
                16,
            ),
        ),
    ),
    _OrgSpec(
        "Riverbend Animal Rescue",
        "help@riverbend.example.org",
        "https://riverbend.example.org",
        "csv",
        "Riverbend volunteer sheet",
        "Animal care",
        "88 Riverbend Road Shelter",
        40.7306,
        -73.9866,
        (
            (
                "Dog Walking Mornings",
                "Walk shelter dogs on the river trail.",
                ["animals", "outdoor"],
                14,
            ),
            (
                "Adoption Fair",
                "Greet families and help with adoptions.",
                ["animals", "people", "events"],
                13,
            ),
            (
                "Shelter Clean-up Day",
                "Deep-clean kennels and the play yard.",
                ["animals", "cleanup"],
                15,
            ),
            (
                "Kitten Socializing",
                "Play with kittens so they are ready for homes.",
                ["animals"],
                12,
            ),
        ),
    ),
    _OrgSpec(
        "Lakeside Literacy Project",
        "read@lakeside.example.org",
        "https://lakeside.example.org",
        "ical_feed",
        "Lakeside Literacy calendar",
        "Education",
        "Lakeside Community Library",
        40.7484,
        -73.9857,
        (
            (
                "Reading Buddies",
                "Read one-on-one with early readers.",
                ["literacy", "kids", "tutoring"],
                14,
            ),
            ("Book Sort", "Sort and shelve donated books.", ["literacy", "sorting"], None),
            (
                "Homework Help Night",
                "Help middle schoolers with homework.",
                ["tutoring", "kids"],
                15,
            ),
            (
                "Library Story Time",
                "Read aloud and lead a craft.",
                ["literacy", "kids", "events"],
                13,
            ),
        ),
    ),
)

# Event start offsets in days from today: 6 in the past three months, 6 in the next six weeks.
EVENT_OFFSETS = (-84, -63, -47, -33, -19, -8, 2, 6, 10, 17, 25, 38)
SLOTS = ((time(9), time(12)), (time(13), time(16)), (time(17), time(19, 30)))

FIRST = (
    "Avery",
    "Blake",
    "Cameron",
    "Dakota",
    "Elliot",
    "Finley",
    "Gray",
    "Harper",
    "Indigo",
    "Jules",
    "Kai",
    "Logan",
    "Marlo",
    "Noor",
    "Oakley",
    "Parker",
    "Quinn",
    "Reese",
    "Sage",
    "Tatum",
)
LAST = (
    "Ashford",
    "Brightwater",
    "Calloway",
    "Dunmore",
    "Everly",
    "Fairbanks",
    "Glenwood",
    "Hollis",
    "Ivers",
    "Juniper",
    "Kestrel",
    "Lindqvist",
    "Marlowe",
    "Northcott",
    "Oakhurst",
    "Pennington",
    "Quillfeather",
    "Rowntree",
    "Stonebrook",
    "Thistlewood",
)
RELIABILITY = (0.97, 0.92, 0.88, 0.8, 0.7, 0.55, 0.4)
INTEREST_POOL = ("food", "animals", "literacy", "kids", "outdoor", "sorting", "people", "events")

# Tables in delete order (children first).
ALL_TABLES: tuple[type[Base], ...] = (
    AuditLog,
    Notification,
    ReportPreset,
    Snapshot,
    Goal,
    HoursEntry,
    Signup,
    Shift,
    Role,
    Opportunity,
    EventOrg,
    Source,
    Organization,
    User,
)


def wipe(session: Session) -> None:
    """Delete every row in every table, children first."""
    for model in ALL_TABLES:
        session.execute(delete(model))
    session.flush()


def _at(day: date, t: time, tz: tzinfo) -> datetime:
    return datetime.combine(day, t, tzinfo=tz)


def seed(session: Session, now: datetime | None = None) -> None:
    """Fill an empty database with the demo story. ``now`` must be timezone-aware."""
    now = now or datetime.now().astimezone()
    tz = now.tzinfo
    assert tz is not None
    today = now.date()
    rng = random.Random(SEED)
    extra = random.Random(SEED + 1)  # M9 details; kept apart so the original story is stable

    profile = User(
        role="volunteer",
        display_name=DEMO_PROFILE_NAME,
        email="jamie.rivera@example.org",
        birth_year=today.year - 16,
        goal_hours=DEMO_GOAL_HOURS,
        interests=["food", "animals", "outdoor"],
        availability={
            "sat": ["morning", "afternoon"],
            "sun": ["afternoon"],
            "wed": ["evening"],
            "fri": ["evening"],
        },
        home_lat=40.7200,
        home_lng=-74.0000,
        settings={"mode": "volunteer", "setup_complete": True, "demo": True},
        is_local_profile=True,
    )
    session.add(profile)

    roster: list[tuple[User, float]] = []
    for i in range(40):
        person = User(
            role="volunteer",
            display_name=f"{FIRST[i % 20]} {LAST[(i * 7) % 20]}",
            email=f"volunteer{i + 1:02d}@example.org",
            birth_year=today.year - rng.randint(14, 70),
            interests=rng.sample(INTEREST_POOL, 3),
            availability={},
            settings={},
        )
        if extra.random() < 0.7:  # most people told the organizer when they're free
            person.availability = {
                day: extra.sample(("morning", "afternoon", "evening"), extra.randint(1, 2))
                for day in extra.sample(("mon", "tue", "wed", "thu", "fri", "sat", "sun"), 3)
            }
        person.home_lat = 40.72 + extra.uniform(-0.12, 0.12)
        person.home_lng = -73.99 + extra.uniform(-0.15, 0.15)
        session.add(person)
        roster.append((person, rng.choice(RELIABILITY)))
    session.flush()

    shifts: list[Shift] = []
    org_names: dict[int, str] = {}
    source_for: dict[int, int] = {}
    for spec in ORGS:
        org = Organization(
            name=spec.name, contact_email=spec.email, website=spec.website, verified=True
        )
        source = Source(
            type=spec.source_type,
            label=spec.source_label,
            config={"demo": True},
            status="ok",
            last_sync_at=now - timedelta(minutes=12),
            last_success_at=now - timedelta(minutes=12),
        )
        session.add_all([org, source])
        session.flush()
        org_names[org.id] = spec.name
        source_for[org.id] = source.id
        spec_index = ORGS.index(spec)
        for e_index, (title, desc, tags, min_age) in enumerate(spec.events):
            offset = EVENT_OFFSETS[e_index * 3 + spec_index]
            start_day = today + timedelta(days=offset)
            event = EventOrg(
                org_id=org.id,
                title=title,
                description=desc,
                location_text=spec.location,
                starts_on=start_day,
                ends_on=start_day + timedelta(days=2),
            )
            session.add(event)
            session.flush()
            session.add(Role(event_id=event.id, name="General volunteer", required_skills=[]))
            opp = Opportunity(
                org_id=org.id,
                event_id=event.id,
                title=title,
                description=desc,
                category=spec.category,
                location_text=spec.location,
                lat=spec.lat,
                lng=spec.lng,
                min_age=min_age,
                tags=tags,
            )
            session.add(opp)
            session.flush()
            for n in range(5):
                day = start_day + timedelta(days=n % 3)
                slot_start, slot_end = SLOTS[(n + e_index) % 3]
                shift = Shift(
                    opportunity_id=opp.id,
                    source_id=source.id,
                    external_id=f"demo-{opp.id}-{n}",
                    starts_at=_at(day, slot_start, tz),
                    ends_at=_at(day, slot_end, tz),
                    capacity=rng.randint(4, 12),
                    filled=0,
                )
                session.add(shift)
                shifts.append(shift)
    session.flush()

    # Roster signups: past shifts get attended / no-show / cancelled history, future get planned.
    hours_rows: list[HoursEntry] = []
    within_72h = sorted(
        (s for s in shifts if now < s.starts_at <= now + timedelta(hours=72)),
        key=lambda s: s.starts_at,
    )
    kept_thin: set[int] = set()  # the forecast flags these as at risk (two different times)
    for candidate in within_72h:
        taken = {s.starts_at for s in within_72h if id(s) in kept_thin}
        if len(kept_thin) < 2 and candidate.starts_at not in taken:
            kept_thin.add(id(candidate))

    def signed_up_at(shift: Shift, at_least_hours: float = 0) -> datetime:
        """Most people sign up days ahead and some at the last minute (fill-curve history)."""
        lead = at_least_hours + 4 + 500 * extra.random() ** 1.5
        return min(now - timedelta(minutes=5), shift.starts_at - timedelta(hours=lead))

    for shift in shifts:
        assert shift.capacity is not None
        past = shift.ends_at < now
        target = rng.randint(max(1, shift.capacity // 3), shift.capacity)
        if not past and rng.random() < 0.25:
            target = max(1, shift.capacity // 4)  # a few thin shifts for the forecast demo
        if id(shift) in kept_thin:
            target = max(1, shift.capacity // 4)
        people = rng.sample(roster, target)
        active = 0
        for person, reliability in people:
            if not past:
                session.add(
                    Signup(
                        user_id=person.id,
                        shift_id=shift.id,
                        status="planned",
                        created_at=signed_up_at(shift),
                    )
                )
                active += 1
                continue
            roll = rng.random()
            if roll < reliability:
                session.add(
                    Signup(
                        user_id=person.id,
                        shift_id=shift.id,
                        status="attended",
                        checked_in_at=shift.starts_at + timedelta(minutes=rng.randint(-10, 15)),
                        created_at=signed_up_at(shift),
                    )
                )
                hours_rows.append(_hours_for(person.id, shift, org_names, "checkin"))
                active += 1
            elif roll < reliability + (1 - reliability) / 2:
                session.add(
                    Signup(
                        user_id=person.id,
                        shift_id=shift.id,
                        status="no_show",
                        created_at=signed_up_at(shift),
                    )
                )
                active += 1
            else:
                session.add(
                    Signup(
                        user_id=person.id,
                        shift_id=shift.id,
                        status="cancelled",
                        cancelled_at=shift.starts_at - timedelta(hours=rng.choice((6, 30, 72))),
                        created_at=signed_up_at(shift, at_least_hours=80),
                    )
                )
        shift.filled = active

    # The demo volunteer: 23 verified hours (six 3-hour shifts, two 2.5-hour evenings).
    past_shifts = [s for s in shifts if s.ends_at < now]
    day_shifts = [s for s in past_shifts if s.starts_at.astimezone(tz).hour < 17]
    evening_shifts = [s for s in past_shifts if s.starts_at.astimezone(tz).hour >= 17]
    for shift in rng.sample(day_shifts, 6) + rng.sample(evening_shifts, 2):
        session.add(
            Signup(
                user_id=profile.id,
                shift_id=shift.id,
                status="attended",
                checked_in_at=shift.starts_at,
            )
        )
        shift.filled = (shift.filled or 0) + 1
        hours_rows.append(_hours_for(profile.id, shift, org_names, "checkin"))
    lakeside = next(oid for oid, name in org_names.items() if name.startswith("Lakeside"))
    hours_rows.append(
        HoursEntry(
            user_id=profile.id,
            org_id=lakeside,
            date=today - timedelta(days=20),
            hours=1.5,
            note="Set up the book drive table at school",
            verification_method="self",
        )
    )

    future = sorted((s for s in shifts if s.starts_at > now), key=lambda s: s.starts_at)
    for shift in future[1:8:3]:
        session.add(Signup(user_id=profile.id, shift_id=shift.id, status="planned"))
        shift.filled = (shift.filled or 0) + 1

    for entry in sorted(hours_rows, key=lambda h: (h.date, h.user_id)):
        ledger.append(session, entry)

    session.add(
        Goal(
            user_id=profile.id,
            name="Presidential Volunteer Service Award",
            target_hours=DEMO_GOAL_HOURS,
            due_date=today + timedelta(days=150),
        )
    )

    for shift in [s for s in future if s.capacity and (s.filled or 0) < s.capacity][:2]:
        opp = session.get(Opportunity, shift.opportunity_id)
        assert opp is not None
        session.add(
            Notification(
                kind="slot.opened",
                payload={
                    "shift_id": shift.id,
                    "opportunity_id": opp.id,
                    "title": opp.title,
                    "org_name": org_names[opp.org_id],
                    "starts_at": shift.starts_at.isoformat(),
                    "open_spots": shift.capacity - (shift.filled or 0),
                },
            )
        )

    # A shift happening right now, so the check-in kiosk has people to check in
    # (including the demo volunteer, whose hours land as verified when checked in).
    maple = ORGS[0]
    maple_id = next(oid for oid, name in org_names.items() if name == maple.name)
    start = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)
    end = start + timedelta(hours=3)
    kiosk_event = EventOrg(
        org_id=maple_id,
        title="Weekday Pantry Shift",
        description="Restock shelves and hand out groceries to neighbors.",
        location_text=maple.location,
        starts_on=start.date(),
        ends_on=end.date(),
    )
    session.add(kiosk_event)
    session.flush()
    kiosk_opp = Opportunity(
        org_id=maple_id,
        event_id=kiosk_event.id,
        title="Weekday Pantry Shift",
        description=kiosk_event.description,
        category=maple.category,
        location_text=maple.location,
        lat=maple.lat,
        lng=maple.lng,
        tags=["food", "indoor"],
    )
    session.add(kiosk_opp)
    session.flush()
    today_shift = Shift(
        opportunity_id=kiosk_opp.id,
        source_id=source_for[maple_id],
        external_id="demo-today",
        starts_at=start,
        ends_at=end,
        capacity=8,
        filled=0,
    )
    session.add(today_shift)
    session.flush()
    for person, _ in rng.sample(roster, 5):
        session.add(Signup(user_id=person.id, shift_id=today_shift.id, status="planned"))
    session.add(Signup(user_id=profile.id, shift_id=today_shift.id, status="planned"))
    today_shift.filled = 6
    session.flush()

    # The same food bank shift, also posted on a community calendar: duplicate merging folds
    # it into the original, whose detail page then says "Also listed on Community Calendar".
    original = next(
        s
        for s in sorted(shifts, key=lambda s: s.starts_at)
        if s.starts_at > now + timedelta(days=3) and s.opportunity.org_id == maple_id
    )
    calendar = Source(
        type="ical_feed",
        label="Community Calendar",
        config={"demo": True},
        status="ok",
        last_sync_at=now - timedelta(minutes=12),
        last_success_at=now - timedelta(minutes=12),
    )
    session.add(calendar)
    session.flush()
    copy_opp = Opportunity(
        org_id=maple_id,
        title=f"Maple Street Food Bank: {original.opportunity.title}",
        description=original.opportunity.description,
        category=maple.category,
        location_text=maple.location,
        tags=list(original.opportunity.tags),
    )
    session.add(copy_opp)
    session.flush()
    session.add(
        Shift(
            opportunity_id=copy_opp.id,
            source_id=calendar.id,
            external_id="demo-calendar-copy",
            starts_at=original.starts_at,
            ends_at=original.ends_at,
        )
    )
    session.flush()
    dedupe.merge_all(session)

    # Starter report presets from the two journeys (imported here to avoid a cycle).
    from backend.services.reports import default_presets, normalize

    for name, spec in default_presets():
        session.add(ReportPreset(owner_id=profile.id, name=name, spec=normalize(spec)))
    session.flush()


def _hours_for(user_id: int, shift: Shift, org_names: dict[int, str], method: str) -> HoursEntry:
    opp_org = shift.opportunity.org_id
    return HoursEntry(
        user_id=user_id,
        shift_id=shift.id,
        org_id=opp_org,
        date=shift.starts_at.astimezone().date(),
        hours=round((shift.ends_at - shift.starts_at).total_seconds() / 3600, 2),
        verified_by=f"{org_names[opp_org]} kiosk",
        verification_method=method,
    )
