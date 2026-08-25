"""
CRUX — development seed data.

Creates a believable slice of the platform so every screen has something real
to render: users with skills and interests, problems across domains, teams with
boards and chat, discussions, a published showcase, reputation and matches.

    python scripts/seed.py            # add seed data (idempotent)
    python scripts/seed.py --reset    # wipe seeded rows first
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import delete, func, select  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.base import AsyncSessionFactory  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.models.problem import (  # noqa: E402
    ChatChannel, ChatMessage, Comment, Discussion, Domain, JoinRequest, Milestone,
    Note, Problem, ProblemSkill, SavedProblem, Showcase, Task, TaskAssignee, Team,
    TeamMember,
)
from app.models.user import (  # noqa: E402
    Connection, Interest, Skill, User, UserInterest, UserLookingFor, UserSkill,
)

PASSWORD = "CruxDemo123"
SEED_TAG = "@crux.demo"

now = datetime.now(timezone.utc)


# -- PEOPLE -----------------------------------------------------
PEOPLE = [
    {
        "email": f"aarav{SEED_TAG}",
        "username": "aaravkumar",
        "full_name": "Aarav Kumar",
        "bio": "ML engineer who grew up on a farm. I build models that work on a 2GB phone.",
        "mission": "Using AI and IoT to make smallholder farming resilient to climate shocks.",
        "location": "Mumbai, India",
        "availability": "part_time",
        "skills": [("machine-learning", "expert"), ("computer-vision", "advanced"),
                   ("python", "expert"), ("iot-mqtt", "intermediate")],
        "interests": ["agriculture", "ai-ml", "climate", "social-impact"],
        "looking_for": ["startup_cofounder", "hackathon_team"],
        "github": "https://github.com/aaravkumar",
    },
    {
        "email": f"priya{SEED_TAG}",
        "username": "priyarajesh",
        "full_name": "Priya Rajesh",
        "bio": "Data scientist focused on medical imaging. Previously radiology research at AIIMS.",
        "mission": "Making diagnostic imaging available where there is no radiologist.",
        "location": "Bangalore, India",
        "availability": "full_time",
        "skills": [("data-science", "expert"), ("computer-vision", "expert"),
                   ("python", "advanced"), ("public-health", "intermediate")],
        "interests": ["healthcare", "ai-ml", "social-impact"],
        "looking_for": ["research_collaborator", "startup_cofounder"],
    },
    {
        "email": f"zara{SEED_TAG}",
        "username": "zaramwangi",
        "full_name": "Zara Mwangi",
        "bio": "IoT developer building low-power sensor networks for rural deployments.",
        "mission": "Cheap, rugged sensors that survive a Kenyan dry season.",
        "location": "Nairobi, Kenya",
        "availability": "part_time",
        "skills": [("iot-mqtt", "expert"), ("embedded-c", "advanced"),
                   ("hardware", "advanced"), ("python", "intermediate")],
        "interests": ["agriculture", "iot", "water", "sustainability"],
        "looking_for": ["hackathon_team", "social_impact"],
    },
    {
        "email": f"diego{SEED_TAG}",
        "username": "diegosantos",
        "full_name": "Diego Santos",
        "bio": "Full-stack engineer and designer. I make research prototypes usable.",
        "mission": "Good interfaces are the difference between a demo and a deployment.",
        "location": "São Paulo, Brazil",
        "availability": "weekends",
        "skills": [("react", "expert"), ("nextjs", "advanced"), ("typescript", "expert"),
                   ("ui-ux-design", "advanced"), ("fastapi", "intermediate")],
        "interests": ["education", "accessibility", "open-source", "urban-tech"],
        "looking_for": ["hackathon_team", "startup_cofounder"],
    },
    {
        "email": f"lena{SEED_TAG}",
        "username": "lenafischer",
        "full_name": "Dr. Lena Fischer",
        "bio": "Environmental chemist. 12 years on water treatment in low-resource settings.",
        "mission": "Clean water should not depend on grid electricity.",
        "location": "Berlin, Germany",
        "availability": "weekends",
        "skills": [("chemistry", "expert"), ("research-methods", "expert"),
                   ("statistics", "advanced"), ("grant-writing", "advanced")],
        "interests": ["water", "sustainability", "research", "climate"],
        "looking_for": ["mentor", "research_collaborator"],
    },
    {
        "email": f"kwame{SEED_TAG}",
        "username": "kwameasante",
        "full_name": "Kwame Asante",
        "bio": "Mechanical engineer turned social entrepreneur. Two hardware startups, one exit.",
        "mission": "Manufacturing that can happen within 50km of the people it serves.",
        "location": "Accra, Ghana",
        "availability": "part_time",
        "skills": [("mechanical-eng", "expert"), ("hardware", "expert"),
                   ("operations", "advanced"), ("finance", "intermediate")],
        "interests": ["energy", "sustainability", "social-impact"],
        "looking_for": ["mentee", "startup_cofounder"],
    },
    {
        "email": f"mei{SEED_TAG}",
        "username": "meilin",
        "full_name": "Mei Lin",
        "bio": "Learning scientist and Python teacher. I care about what actually sticks.",
        "mission": "Education tools that respect how people really learn.",
        "location": "Singapore",
        "availability": "full_time",
        "skills": [("education-design", "expert"), ("python", "advanced"),
                   ("research-methods", "advanced"), ("technical-writing", "expert")],
        "interests": ["education", "accessibility", "research"],
        "looking_for": ["research_collaborator", "hackathon_team"],
    },
    {
        "email": f"omar{SEED_TAG}",
        "username": "omarhassan",
        "full_name": "Omar Hassan",
        "bio": "Backend and infra. I keep things running when the demo becomes a product.",
        "mission": "Boring infrastructure so the interesting parts can be interesting.",
        "location": "Cairo, Egypt",
        "availability": "part_time",
        "skills": [("fastapi", "expert"), ("postgresql", "expert"), ("docker", "advanced"),
                   ("cloud", "advanced"), ("python", "expert")],
        "interests": ["open-source", "ai-ml", "civic-tech"],
        "looking_for": ["hackathon_team", "startup_cofounder"],
    },
]


# -- PROBLEMS ---------------------------------------------------
PROBLEMS = [
    {
        "author": "aaravkumar",
        "domain": "agriculture",
        "title": "AI-powered crop disease detection for smallholder farms",
        "description": (
            "Smallholder farmers lose 20-40% of their yield to diseases they identify too late. "
            "Existing tools assume a reliable internet connection and a recent smartphone - "
            "neither of which holds in the places where the losses are worst.\n\n"
            "We want to build an offline-first mobile tool that identifies the most common leaf "
            "diseases from a single photo and returns a treatment recommendation in the farmer's "
            "own language. The model has to run on a 2GB Android device with no network.\n\n"
            "Open questions: which crops to cover first, how to collect a representative dataset "
            "without a huge field budget, and how to keep false positives low enough that farmers "
            "keep trusting it."
        ),
        "impact": "social",
        "duration": "3_6_months",
        "team_size": 5,
        "skills": ["machine-learning", "computer-vision", "react-native", "agriculture-science"],
        "views": 1247,
    },
    {
        "author": "lenafischer",
        "domain": "water",
        "title": "Solar-powered water purification for off-grid communities",
        "description": (
            "Roughly 2 billion people drink water from an unsafe source. Existing purification "
            "either needs grid electricity, consumable filters that need a supply chain, or "
            "chemicals that need training to dose correctly.\n\n"
            "We are looking at solar-thermal pasteurisation combined with ceramic pre-filtration: "
            "no consumables, no electricity, and a failure mode that is obvious to the user.\n\n"
            "We need a mechanical engineer for the enclosure, someone who can design for local "
            "manufacture, and a field partner willing to run a 20-household pilot."
        ),
        "impact": "health",
        "duration": "6_12_months",
        "team_size": 6,
        "skills": ["chemistry", "mechanical-eng", "hardware", "research-methods"],
        "views": 892,
    },
    {
        "author": "priyarajesh",
        "domain": "healthcare",
        "title": "Offline diagnostic triage for clinics without a radiologist",
        "description": (
            "In much of rural India a chest X-ray is taken locally but read days later, if at all. "
            "The delay is usually the whole problem: TB and pneumonia are both treatable when "
            "caught early.\n\n"
            "The goal is a triage tool - not a diagnosis - that flags films needing urgent human "
            "review, running entirely on a clinic laptop with no cloud dependency.\n\n"
            "The hard parts are calibration across machines from different decades, and designing "
            "the interface so it never reads as a substitute for a clinician."
        ),
        "impact": "health",
        "duration": "6_12_months",
        "team_size": 5,
        "skills": ["machine-learning", "computer-vision", "public-health", "ui-ux-design"],
        "views": 1103,
    },
    {
        "author": "meilin",
        "domain": "education",
        "title": "Adaptive practice for students sharing one classroom device",
        "description": (
            "Adaptive learning tools assume one device per student. In the classrooms that would "
            "benefit most, thirty students share four tablets, and sessions are eight minutes long.\n\n"
            "We want to design practice that adapts across interrupted, shared sessions: fast "
            "identity switching, state that survives a dead battery, and a teacher view that is "
            "readable at a glance between classes.\n\n"
            "Looking for a learning scientist, a frontend engineer who enjoys offline sync, and a "
            "teacher willing to tell us when we are wrong."
        ),
        "impact": "education",
        "duration": "3_6_months",
        "team_size": 4,
        "skills": ["education-design", "react", "typescript", "research-methods"],
        "views": 634,
    },
    {
        "author": "kwameasante",
        "domain": "energy",
        "title": "Repairable solar home systems built from local supply chains",
        "description": (
            "Pay-as-you-go solar reached millions of homes, then a lot of it became e-waste. The "
            "failure is rarely the panel - it is a proprietary controller nobody local can fix.\n\n"
            "We want a reference design for a solar home system whose every replaceable part can "
            "be sourced within the country it is deployed in, with a repair manual a technician "
            "can follow after a one-day course.\n\n"
            "Needs: power electronics, someone who has actually run a hardware supply chain in "
            "West Africa, and a documentation lead."
        ),
        "impact": "environmental",
        "duration": "over_1_year",
        "team_size": 6,
        "skills": ["electrical-eng", "hardware", "operations", "technical-writing"],
        "views": 521,
    },
    {
        "author": "zaramwangi",
        "domain": "agriculture",
        "title": "Low-cost soil moisture sensing that survives a full season",
        "description": (
            "Capacitive soil sensors are cheap and everywhere, and most of them drift badly or "
            "corrode within one growing season. Farmers stop trusting the numbers, and then stop "
            "using the system.\n\n"
            "We want to characterise which cheap sensor designs actually survive 6 months in the "
            "field, and publish an open reference design with the calibration procedure.\n\n"
            "This is deliberately an unglamorous measurement problem. It is also the thing every "
            "precision-agriculture project quietly depends on."
        ),
        "impact": "environmental",
        "duration": "3_6_months",
        "team_size": 4,
        "skills": ["iot-mqtt", "embedded-c", "hardware", "statistics"],
        "views": 418,
    },
    {
        "author": "diegosantos",
        "domain": "civic-tech",
        "title": "Making municipal budgets legible to the people who fund them",
        "description": (
            "Most city budgets are published as a 300-page PDF. Technically that is transparency; "
            "practically, almost nobody can answer 'what changed in my neighbourhood this year?'\n\n"
            "We want an open pipeline that ingests published budget documents and produces a "
            "browsable, comparable view by district and category - starting with three cities and "
            "designed so a fourth is a config change, not a rewrite.\n\n"
            "Needs data engineering, frontend, and someone who has worked inside a municipal "
            "finance office and knows where the bodies are buried."
        ),
        "impact": "social",
        "duration": "3_6_months",
        "team_size": 5,
        "skills": ["data-engineering", "react", "policy", "typescript"],
        "views": 377,
    },
    {
        "author": "omarhassan",
        "domain": "open-science",
        "title": "Reproducible environments for research code that outlives the PhD",
        "description": (
            "A depressing share of published computational research cannot be re-run three years "
            "later. The code is on GitHub, but the environment that made it work is gone.\n\n"
            "We want tooling that makes archiving a working environment the path of least "
            "resistance at submission time, rather than an afterthought - and that produces "
            "something a reviewer can actually launch in under a minute.\n\n"
            "Looking for people who have felt this pain from both sides: as an author and as "
            "someone who tried to reproduce someone else's results."
        ),
        "impact": "technology",
        "duration": "1_3_months",
        "team_size": 4,
        "skills": ["docker", "python", "cloud", "technical-writing"],
        "views": 298,
    },
]


# -- TEAMS ------------------------------------------------------
TEAMS = [
    {
        "problem": "AI-powered crop disease detection for smallholder farms",
        "name": "CropGuard AI",
        "mission": "Offline-first leaf disease detection that runs on the phones farmers own.",
        "leader": "aaravkumar",
        "members": [("priyarajesh", "member"), ("zaramwangi", "member"), ("kwameasante", "mentor")],
        "max_size": 5,
        "milestones": [
            ("Define scope and success metrics", True, -40),
            ("Collect and annotate leaf dataset", True, -20),
            ("Ship v1 model at 85% top-1", False, 14),
            ("Field pilot with 20 farms", False, 60),
        ],
        "tasks": [
            ("Define problem scope & success metrics", "done", "high", ["aaravkumar"]),
            ("Collect and annotate leaf disease dataset", "done", "high", ["priyarajesh"]),
            ("Benchmark MobileNetV3 vs EfficientNet-Lite", "done", "medium", ["aaravkumar"]),
            ("Quantise model to int8 and measure on-device latency", "in_progress", "critical",
             ["aaravkumar", "priyarajesh"]),
            ("Sensor firmware v1.2 - deep sleep between reads", "in_progress", "high", ["zaramwangi"]),
            ("Treatment recommendation copy in Hindi and Swahili", "in_review", "medium", ["meilin"]),
            ("Design the offline-first sync layer", "backlog", "medium", ["aaravkumar"]),
            ("Farmer-facing UI: one-handed, glove-friendly", "backlog", "low", ["diegosantos"]),
        ],
        "notes": [
            ("Model selection notes",
             "MobileNetV3-Small quantised to int8 gets us 47ms on a Redmi 9A, which is inside "
             "budget. EfficientNet-Lite0 is 3 points more accurate but 3x the latency - not worth "
             "it until we know accuracy is the binding constraint.\n\n"
             "Decision: ship MobileNetV3, revisit after the field pilot."),
            ("Dataset sources",
             "PlantVillage gets us started but it is studio-lit and unrepresentative. We need "
             "field photos: bad light, dirty leaves, motion blur.\n\n"
             "Zara's contacts in Nakuru can get us ~2000 real photos over the next six weeks."),
        ],
        "messages": [
            ("aaravkumar", "Quantised model is down to 47ms on the Redmi 9A. That's inside budget."),
            ("priyarajesh", "Nice. What did we lose on accuracy?"),
            ("aaravkumar", "1.8 points top-1. Worth it - 140ms was unusable in the field test."),
            ("zaramwangi", "Firmware v1.2 is holding 6 days on a single charge with hourly reads."),
            ("kwameasante", "Before the pilot, budget for 30% sensor loss. Goats are undefeated."),
        ],
        "showcase": {
            "title": "CropGuard: offline leaf disease detection",
            "description": (
                "A quantised computer-vision model that identifies the eight most common leaf "
                "diseases in maize and tomato from a single phone photo, running entirely "
                "offline on devices as old as a Redmi 9A.\n\n"
                "Treatment guidance is delivered in the farmer's language, and the model reports "
                "its own uncertainty rather than guessing when a photo is unclear.\n\n"
                "Piloted across 20 farms in Nakuru County over one growing season."
            ),
            "github": "https://github.com/cropguard/cropguard-mobile",
            "demo": "https://cropguard.example.org",
            "metrics": {
                "farmers_reached": 1240,
                "detection_accuracy_pct": 87,
                "avg_inference_ms": 47,
                "yield_loss_reduction_pct": 18,
                "languages_supported": 5,
            },
        },
    },
    {
        "problem": "Solar-powered water purification for off-grid communities",
        "name": "ClearFlow",
        "mission": "Solar-thermal pasteurisation with no consumables and an obvious failure mode.",
        "leader": "lenafischer",
        "members": [("kwameasante", "member"), ("omarhassan", "member")],
        "max_size": 6,
        "milestones": [
            ("Literature review and prior-art scan", True, -30),
            ("Bench prototype hitting 65C sustained", False, 21),
            ("Design for local manufacture", False, 75),
        ],
        "tasks": [
            ("Survey existing solar pasteurisation designs", "done", "high", ["lenafischer"]),
            ("Thermal model of the collector", "in_progress", "high", ["lenafischer"]),
            ("Source ceramic pre-filters locally in Ghana", "in_progress", "medium", ["kwameasante"]),
            ("Design the temperature indicator (no electronics)", "backlog", "high", ["kwameasante"]),
            ("Pilot site selection criteria", "backlog", "medium", []),
        ],
        "notes": [
            ("Why not UV",
             "UV-C is effective and cheap per litre, but every design we found needs either grid "
             "power or a lamp that has to be replaced annually. That reintroduces exactly the "
             "supply chain we are trying to design out.\n\n"
             "Solar-thermal is less efficient and we are accepting that trade deliberately."),
        ],
        "messages": [
            ("lenafischer", "Thermal model says we hit 65C sustained with a 1.2m2 collector."),
            ("kwameasante", "1.2m2 is manufacturable here. Above 2m2 and we're importing."),
            ("omarhassan", "I can put together the data logging for the bench tests this week."),
        ],
    },
    {
        "problem": "Adaptive practice for students sharing one classroom device",
        "name": "EightMinutes",
        "mission": "Practice that adapts across interrupted, shared, eight-minute sessions.",
        "leader": "meilin",
        "members": [("diegosantos", "member")],
        "max_size": 4,
        "milestones": [
            ("Classroom observation study", True, -15),
            ("Prototype the identity-switch flow", False, 10),
        ],
        "tasks": [
            ("Observe 6 classrooms, log session lengths", "done", "high", ["meilin"]),
            ("Design fast student switching (under 3 seconds)", "in_progress", "critical",
             ["diegosantos"]),
            ("Offline state model that survives a dead battery", "in_progress", "high",
             ["diegosantos"]),
            ("Teacher dashboard: readable in 10 seconds", "backlog", "medium", ["meilin"]),
        ],
        "notes": [
            ("Observation notes: what we got wrong",
             "We assumed the constraint was device count. It is not - it is transition time. "
             "Students lose 90 seconds of an 8-minute session just getting to their own state.\n\n"
             "That reframes the whole product: the adaptive engine is not the hard part."),
        ],
        "messages": [
            ("meilin", "Observation data is in. Median usable session is 6m20s, not 8."),
            ("diegosantos", "That kills the login screen entirely. Going to try a photo-grid picker."),
        ],
    },
]


# -- DISCUSSIONS ------------------------------------------------
DISCUSSIONS = [
    {
        "problem": "AI-powered crop disease detection for smallholder farms",
        "author": "priyarajesh",
        "title": "Which model architecture should we start with?",
        "category": "question",
        "comments": [
            ("priyarajesh",
             "I'd lean towards a small CNN we can quantise aggressively. Transformers are "
             "tempting but the latency budget on a 2GB device is brutal.", []),
            ("aaravkumar",
             "Agreed. I benchmarked MobileNetV3-Small at 47ms int8 versus 140ms for "
             "EfficientNet-Lite0. The accuracy gap is under 2 points - not worth 3x latency.",
             [("zaramwangi", "47ms is well inside what feels instant. Ship it.")]),
            ("meilin",
             "One thing from the education side: whatever you pick, please surface uncertainty. "
             "A confident wrong answer costs more trust than an honest 'unclear photo'.", []),
        ],
    },
    {
        "problem": "AI-powered crop disease detection for smallholder farms",
        "author": "zaramwangi",
        "title": "Field dataset: how do we collect without a big budget?",
        "category": "idea",
        "comments": [
            ("zaramwangi",
             "PlantVillage is studio-lit and won't generalise. I can get ~2000 real field photos "
             "through extension officers in Nakuru if we cover their data costs.", []),
            ("aaravkumar",
             "That's the single highest-leverage thing we could do. Budgeted.", []),
        ],
    },
    {
        "problem": "Solar-powered water purification for off-grid communities",
        "author": "kwameasante",
        "title": "Manufacturing constraints we should design around now",
        "category": "resource",
        "comments": [
            ("kwameasante",
             "Anything over 2m2 of collector means importing, which defeats the purpose. Also: "
             "if it needs a weld, it needs a welder, and that's a real constraint outside cities.",
             []),
            ("lenafischer",
             "Very useful. I'll re-run the thermal model with a 1.2m2 ceiling and see what we "
             "give up.", []),
        ],
    },
    {
        "problem": "Offline diagnostic triage for clinics without a radiologist",
        "author": "priyarajesh",
        "title": "Framing this as triage, not diagnosis",
        "category": "general",
        "comments": [
            ("priyarajesh",
             "I want to be strict about this from day one. The tool orders a queue; it does not "
             "produce a finding. Every piece of copy and UI should reinforce that.", []),
            ("lenafischer",
             "Strongly agree, and it also makes the regulatory path far more tractable.", []),
        ],
    },
]


async def clear_seed_data(db) -> None:
    """Remove previously seeded rows, identified by the demo email tag."""
    seeded_ids = (
        await db.execute(select(User.id).where(User.email.like(f"%{SEED_TAG}")))
    ).scalars().all()
    if not seeded_ids:
        print("  nothing to clear")
        return

    problem_ids = (
        await db.execute(select(Problem.id).where(Problem.created_by.in_(seeded_ids)))
    ).scalars().all()

    if problem_ids:
        # Teams, discussions and showcases cascade from problems.
        await db.execute(delete(Problem).where(Problem.id.in_(problem_ids)))
    await db.execute(delete(User).where(User.id.in_(seeded_ids)))
    await db.commit()
    print(f"  cleared {len(seeded_ids)} users and {len(problem_ids)} problems")


async def seed(reset: bool = False) -> None:
    print("Initialising database...")
    await init_db()

    async with AsyncSessionFactory() as db:
        if reset:
            print("Clearing previous seed data...")
            await clear_seed_data(db)

        existing = (
            await db.execute(
                select(func.count(User.id)).where(User.email.like(f"%{SEED_TAG}"))
            )
        ).scalar_one()
        if existing:
            print(f"\nSeed data already present ({existing} demo users).")
            print("Run with --reset to rebuild it.\n")
            return

        skills = {s.slug: s for s in (await db.execute(select(Skill))).scalars().all()}
        interests = {i.slug: i for i in (await db.execute(select(Interest))).scalars().all()}
        domains = {d.slug: d for d in (await db.execute(select(Domain))).scalars().all()}

        # -- Users ------------------------------------------------
        print("Creating users...")
        users: dict[str, User] = {}
        hashed = hash_password(PASSWORD)
        for spec in PEOPLE:
            user = User(
                email=spec["email"],
                username=spec["username"],
                full_name=spec["full_name"],
                hashed_password=hashed,
                bio=spec["bio"],
                mission_statement=spec["mission"],
                location=spec["location"],
                availability=spec["availability"],
                email_verified=True,
                github_url=spec.get("github"),
            )
            db.add(user)
            users[spec["username"]] = user
        await db.flush()

        for spec in PEOPLE:
            user = users[spec["username"]]
            for slug, level in spec["skills"]:
                if slug in skills:
                    db.add(UserSkill(user_id=user.id, skill_id=skills[slug].id, level=level))
            for slug in spec["interests"]:
                if slug in interests:
                    db.add(UserInterest(user_id=user.id, interest_id=interests[slug].id))
            for value in spec["looking_for"]:
                db.add(UserLookingFor(user_id=user.id, looking_for=value))
        await db.flush()
        print(f"  {len(users)} users")

        # -- Problems ---------------------------------------------
        print("Creating problems...")
        problems: dict[str, Problem] = {}
        for index, spec in enumerate(PROBLEMS):
            from app.utils.slugify import slugify

            problem = Problem(
                created_by=users[spec["author"]].id,
                domain_id=domains[spec["domain"]].id if spec["domain"] in domains else None,
                title=spec["title"],
                slug=slugify(spec["title"]),
                description=spec["description"],
                impact_category=spec["impact"],
                duration=spec["duration"],
                expected_team_size=spec["team_size"],
                is_remote=True,
                view_count=spec["views"],
                created_at=now - timedelta(days=45 - index * 4),
            )
            db.add(problem)
            problems[spec["title"]] = problem
        await db.flush()

        for spec in PROBLEMS:
            problem = problems[spec["title"]]
            for slug in spec["skills"]:
                if slug in skills:
                    db.add(
                        ProblemSkill(
                            problem_id=problem.id, skill_id=skills[slug].id, is_required=True
                        )
                    )
        await db.flush()
        print(f"  {len(problems)} problems")

        # -- Teams and workspaces ---------------------------------
        print("Creating teams and workspaces...")
        from app.utils.slugify import slugify

        team_count = task_count = 0
        for spec in TEAMS:
            problem = problems[spec["problem"]]
            team = Team(
                problem_id=problem.id,
                name=spec["name"],
                slug=slugify(spec["name"]),
                mission=spec["mission"],
                max_size=spec["max_size"],
                is_recruiting=True,
            )
            db.add(team)
            await db.flush()
            team_count += 1

            problem.status = "in_progress"

            db.add(
                TeamMember(team_id=team.id, user_id=users[spec["leader"]].id, role="leader")
            )
            for username, role in spec["members"]:
                db.add(TeamMember(team_id=team.id, user_id=users[username].id, role=role))

            channels = {}
            for name, description, is_default in [
                ("general", "Team announcements and general discussion", True),
                ("resources", "Papers, datasets, and references", False),
            ]:
                channel = ChatChannel(
                    team_id=team.id, name=name, description=description,
                    is_default=is_default, created_by=users[spec["leader"]].id,
                )
                db.add(channel)
                channels[name] = channel
            await db.flush()

            milestones = []
            for order, (title, complete, day_offset) in enumerate(spec["milestones"]):
                milestone = Milestone(
                    team_id=team.id,
                    created_by=users[spec["leader"]].id,
                    title=title,
                    is_complete=complete,
                    completed_at=now + timedelta(days=day_offset) if complete else None,
                    due_date=now + timedelta(days=day_offset),
                    sort_order=order,
                )
                db.add(milestone)
                milestones.append(milestone)
            await db.flush()

            for order, (title, status, priority, assignees) in enumerate(spec["tasks"]):
                task = Task(
                    team_id=team.id,
                    created_by=users[spec["leader"]].id,
                    title=title,
                    status=status,
                    priority=priority,
                    sort_order=order,
                    progress_pct=100 if status == "done" else (50 if status == "in_review" else 0),
                    completed_at=now - timedelta(days=3) if status == "done" else None,
                    milestone_id=milestones[0].id if milestones and status == "done" else None,
                    due_date=now + timedelta(days=7 + order * 3) if status != "done" else None,
                )
                db.add(task)
                await db.flush()
                task_count += 1
                for username in assignees:
                    if username in users:
                        db.add(TaskAssignee(task_id=task.id, user_id=users[username].id))

            for title, content in spec["notes"]:
                db.add(
                    Note(
                        team_id=team.id,
                        created_by=users[spec["leader"]].id,
                        title=title,
                        content=content,
                    )
                )

            for offset, (username, content) in enumerate(spec["messages"]):
                db.add(
                    ChatMessage(
                        channel_id=channels["general"].id,
                        sender_id=users[username].id,
                        content=content,
                        created_at=now - timedelta(hours=len(spec["messages"]) - offset),
                    )
                )

            if "showcase" in spec:
                showcase_spec = spec["showcase"]
                db.add(
                    Showcase(
                        team_id=team.id,
                        problem_id=problem.id,
                        title=showcase_spec["title"],
                        description=showcase_spec["description"],
                        github_url=showcase_spec["github"],
                        demo_url=showcase_spec.get("demo"),
                        impact_metrics=showcase_spec["metrics"],
                        is_published=True,
                        view_count=486,
                    )
                )
                problem.status = "completed"

        await db.flush()
        print(f"  {team_count} teams, {task_count} tasks")

        # -- Join requests (so leaders have something to review) ---
        cropguard = (
            await db.execute(select(Team).where(Team.slug == "cropguard-ai"))
        ).scalar_one_or_none()
        if cropguard is not None:
            db.add(
                JoinRequest(
                    team_id=cropguard.id,
                    user_id=users["diegosantos"].id,
                    message=(
                        "I built the offline sync layer for a field-data app in Brazil - happy to "
                        "take the farmer-facing UI and the sync design."
                    ),
                )
            )

        # -- Discussions ------------------------------------------
        print("Creating discussions...")
        comment_count = 0
        for spec in DISCUSSIONS:
            discussion = Discussion(
                problem_id=problems[spec["problem"]].id,
                created_by=users[spec["author"]].id,
                title=spec["title"],
                category=spec["category"],
                view_count=40 + comment_count * 7,
            )
            db.add(discussion)
            await db.flush()

            for username, body, replies in spec["comments"]:
                comment = Comment(
                    discussion_id=discussion.id,
                    author_id=users[username].id,
                    body=body,
                    upvotes=len(replies) * 2,
                )
                db.add(comment)
                await db.flush()
                comment_count += 1

                for reply_user, reply_body in replies:
                    db.add(
                        Comment(
                            discussion_id=discussion.id,
                            parent_id=comment.id,
                            author_id=users[reply_user].id,
                            body=reply_body,
                        )
                    )
                    comment_count += 1
        await db.flush()
        print(f"  {len(DISCUSSIONS)} discussions, {comment_count} comments")

        # -- Connections and saved problems ------------------------
        db.add_all([
            Connection(requester_id=users["aaravkumar"].id,
                       addressee_id=users["zaramwangi"].id, status="accepted"),
            Connection(requester_id=users["aaravkumar"].id,
                       addressee_id=users["priyarajesh"].id, status="accepted"),
            Connection(requester_id=users["lenafischer"].id,
                       addressee_id=users["kwameasante"].id, status="accepted"),
            Connection(requester_id=users["diegosantos"].id,
                       addressee_id=users["aaravkumar"].id, status="pending"),
        ])
        db.add_all([
            SavedProblem(user_id=users["diegosantos"].id,
                         problem_id=problems[PROBLEMS[0]["title"]].id),
            SavedProblem(user_id=users["omarhassan"].id,
                         problem_id=problems[PROBLEMS[2]["title"]].id),
        ])

        await db.commit()

    # -- Reputation, badges and embeddings -------------------------
    print("Computing reputation, badges and match embeddings...")
    async with AsyncSessionFactory() as db:
        from app.services.reputation_service import ReputationService

        reputation = ReputationService(db)
        seeded = (
            await db.execute(select(User).where(User.email.like(f"%{SEED_TAG}")))
        ).scalars().all()

        for user in seeded:
            problems_posted = (
                await db.execute(
                    select(func.count(Problem.id)).where(Problem.created_by == user.id)
                )
            ).scalar_one()
            for _ in range(problems_posted):
                await reputation.award(user.id, "problem_posted", description="Posted a problem")

            memberships = (
                await db.execute(
                    select(TeamMember).where(TeamMember.user_id == user.id)
                )
            ).scalars().all()
            for membership in memberships:
                await reputation.award(
                    user.id, "team_joined", description="Joined a team",
                    context_id=membership.team_id, context_type="team", once_per_context=True,
                )

            done_tasks = (
                await db.execute(
                    select(Task.id)
                    .join(TaskAssignee, TaskAssignee.task_id == Task.id)
                    .where(TaskAssignee.user_id == user.id, Task.status == "done")
                )
            ).scalars().all()
            for task_id in done_tasks:
                await reputation.award(
                    user.id, "task_completed", description="Completed a task",
                    context_id=task_id, context_type="task", once_per_context=True,
                )
        await db.commit()

    async with AsyncSessionFactory() as db:
        from app.services.matching_service import refresh_all_embeddings

        await refresh_all_embeddings(db)

    print(
        "\n"
        "  Seed complete.\n\n"
        f"  Sign in with any of these (password: {PASSWORD}):\n"
        + "".join(f"    {p['email']:<28} {p['full_name']}\n" for p in PEOPLE)
        + "\n"
        "  To make one of them an admin, set ADMIN_EMAILS in .env and restart:\n"
        f"    ADMIN_EMAILS=aarav{SEED_TAG}\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed CRUX with development data")
    parser.add_argument("--reset", action="store_true", help="wipe seeded rows first")
    args = parser.parse_args()
    asyncio.run(seed(reset=args.reset))
