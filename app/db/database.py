import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Optional


def _default_db_path() -> Path:
    # Vercel serverless filesystem is read-only outside /tmp
    if os.getenv("VERCEL") or os.getenv("VERCEL_ENV"):
        return Path("/tmp/kaamnexa.db")
    base_dir = Path(__file__).resolve().parent.parent.parent
    data_dir = base_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "kaamnexa.db"


DB_PATH = Path(os.getenv("KAAMNEXA_DB_PATH", str(_default_db_path())))


SEED_WORKERS = [
    {
        "name": "Ramesh Vishwakarma",
        "primary_skill": "Electrician",
        "skills": ["Electrician", "Ceiling Fan Repair", "Switchboard Wiring", "MCB Repair", "Inverter Setup"],
        "category": "Electrical Repair",
        "city": "Indore",
        "area": "Vijay Nagar",
        "experience_years": 7,
        "rating": 4.8,
        "is_available": True,
        "phone_type": "smartphone",
        "preferred_language": "hi",
        "hunar_headline": "7 saal anubhavi Electrician — Fan, Switchboard aur Ghar ki Wiring ke visheshagya",
    },
    {
        "name": "Suresh Patidar",
        "primary_skill": "Electrician",
        "skills": ["Electrician", "Fan Installation", "Switch Replacement", "LED Fitting"],
        "category": "Electrical Repair",
        "city": "Indore",
        "area": "Palasia",
        "experience_years": 4,
        "rating": 4.5,
        "is_available": True,
        "phone_type": "keypad",
        "preferred_language": "hi",
        "hunar_headline": "4 saal anubhavi Electrician — Ghar aur dukaan ke bijli kaam ke liye uplabdh",
    },
    {
        "name": "Mahesh Sen",
        "primary_skill": "Painter",
        "skills": ["Painter", "Interior Wall Painting", "Putty", "Waterproofing"],
        "category": "Painting",
        "city": "Indore",
        "area": "Bhawarkua",
        "experience_years": 5,
        "rating": 4.7,
        "is_available": True,
        "phone_type": "smartphone",
        "preferred_language": "hi",
        "hunar_headline": "5 saal anubhavi Wall Painter — Putty, Primer aur Interior Painting",
    },
    {
        "name": "Kamlesh Yadav",
        "primary_skill": "Plumber",
        "skills": ["Plumber", "Tap Repair", "Pipe Leakage", "Water Tank Fitting"],
        "category": "Plumbing",
        "city": "Indore",
        "area": "Rajwada",
        "experience_years": 6,
        "rating": 4.6,
        "is_available": True,
        "phone_type": "keypad",
        "preferred_language": "hi",
        "hunar_headline": "6 saal anubhavi Plumber — Nal, Pipe leakage aur Bathroom fitting",
    },
    {
        "name": "Deepak Sharma",
        "primary_skill": "Carpenter",
        "skills": ["Carpenter", "Door Lock Repair", "Cupboard Repair", "Wooden Furniture"],
        "category": "Carpentry",
        "city": "Bhopal",
        "area": "MP Nagar",
        "experience_years": 8,
        "rating": 4.9,
        "is_available": True,
        "phone_type": "smartphone",
        "preferred_language": "hi",
        "hunar_headline": "8 saal anubhavi Carpenter — Darwaza, Almirah aur Lakdi ke sabhi kaam",
    },
    {
        "name": "Imran Khan",
        "primary_skill": "AC Technician",
        "skills": ["AC Technician", "AC Servicing", "Cooling Repair", "Electrician"],
        "category": "Appliance Repair",
        "city": "Indore",
        "area": "Sapna Sangeeta",
        "experience_years": 5,
        "rating": 4.6,
        "is_available": False,
        "phone_type": "smartphone",
        "preferred_language": "hi",
        "hunar_headline": "AC Servicing aur Cooling Repair Technician",
    },
]


SEED_JOBS = [
    {
        "job_title": "Ceiling Fan aur Switch Board Repair",
        "category": "Electrical Repair",
        "required_skills": ["Electrician", "Ceiling Fan Repair", "Switchboard Wiring"],
        "work_description": "Bedroom ceiling fan slow chal raha hai aur 2 switch kharab hain. Inspection aur repair chahiye.",
        "work_description_hi": "बेडरूम का सीलिंग फैन धीरे चल रहा है और 2 स्विच खराब हैं। मरम्मत की जरूरत है।",
        "city": "Indore",
        "locality": "Vijay Nagar",
        "estimated_complexity": "low",
        "ivr_summary_hi": "Indore Vijay Nagar me pankha aur 2 switch theek karne ka kaam hai.",
    }
]


@contextmanager
def get_connection(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    target = db_path or DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Optional[Path] = None) -> None:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS workers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                primary_skill TEXT NOT NULL,
                skills_json TEXT NOT NULL,
                category TEXT NOT NULL,
                city TEXT NOT NULL,
                area TEXT NOT NULL,
                experience_years INTEGER NOT NULL DEFAULT 0,
                rating REAL NOT NULL DEFAULT 4.5,
                is_available INTEGER NOT NULL DEFAULT 1,
                phone_type TEXT NOT NULL DEFAULT 'smartphone',
                preferred_language TEXT NOT NULL DEFAULT 'hi',
                hunar_headline TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_title TEXT NOT NULL,
                category TEXT NOT NULL,
                required_skills_json TEXT NOT NULL,
                work_description TEXT NOT NULL,
                work_description_hi TEXT NOT NULL,
                city TEXT,
                locality TEXT,
                estimated_complexity TEXT NOT NULL,
                ivr_summary_hi TEXT NOT NULL
            )
            """
        )

        worker_count = conn.execute("SELECT COUNT(*) FROM workers").fetchone()[0]
        if worker_count == 0:
            for w in SEED_WORKERS:
                conn.execute(
                    """
                    INSERT INTO workers (
                        name, primary_skill, skills_json, category, city, area,
                        experience_years, rating, is_available, phone_type,
                        preferred_language, hunar_headline
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        w["name"],
                        w["primary_skill"],
                        json.dumps(w["skills"]),
                        w["category"],
                        w["city"],
                        w["area"],
                        w["experience_years"],
                        w["rating"],
                        1 if w["is_available"] else 0,
                        w["phone_type"],
                        w["preferred_language"],
                        w["hunar_headline"],
                    ),
                )

        job_count = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        if job_count == 0:
            for j in SEED_JOBS:
                conn.execute(
                    """
                    INSERT INTO jobs (
                        job_title, category, required_skills_json,
                        work_description, work_description_hi, city, locality,
                        estimated_complexity, ivr_summary_hi
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        j["job_title"],
                        j["category"],
                        json.dumps(j["required_skills"]),
                        j["work_description"],
                        j["work_description_hi"],
                        j["city"],
                        j["locality"],
                        j["estimated_complexity"],
                        j["ivr_summary_hi"],
                    ),
                )


def _row_to_worker(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "primary_skill": row["primary_skill"],
        "skills": json.loads(row["skills_json"]),
        "category": row["category"],
        "city": row["city"],
        "area": row["area"],
        "experience_years": row["experience_years"],
        "rating": row["rating"],
        "is_available": bool(row["is_available"]),
        "phone_type": row["phone_type"],
        "preferred_language": row["preferred_language"],
        "hunar_headline": row["hunar_headline"],
    }


def filter_workers(
    required_skill: Optional[str] = None,
    job_category: Optional[str] = None,
    secondary_skills: Optional[list[str]] = None,
    city: Optional[str] = None,
    only_available: bool = True,
    limit: int = 5,
    db_path: Optional[Path] = None,
) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        query = "SELECT * FROM workers WHERE 1=1"
        params: list[Any] = []
        if only_available:
            query += " AND is_available = 1"
        if city:
            query += " AND LOWER(city) = LOWER(?)"
            params.append(city.strip())

        rows = conn.execute(query, params).fetchall()

    workers = [_row_to_worker(r) for r in rows]
    search_terms = []
    if required_skill:
        search_terms.append(required_skill.lower().strip())
    if job_category:
        search_terms.append(job_category.lower().strip())
    if secondary_skills:
        search_terms.extend(s.lower().strip() for s in secondary_skills if s.strip())

    scored: list[tuple[int, float, dict[str, Any]]] = []
    for w in workers:
        haystack = " ".join(
            [w["primary_skill"], w["category"], *w["skills"], w["hunar_headline"]]
        ).lower()
        score = 0
        if required_skill and required_skill.lower().strip() in w["primary_skill"].lower():
            score += 5
        if job_category and job_category.lower().strip() in w["category"].lower():
            score += 3
        for term in search_terms:
            if term and term in haystack:
                score += 2
        if score > 0:
            scored.append((score, w["rating"], w))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in scored[:limit]]


def insert_worker(worker: dict[str, Any], db_path: Optional[Path] = None) -> int:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO workers (
                name, primary_skill, skills_json, category, city, area,
                experience_years, rating, is_available, phone_type,
                preferred_language, hunar_headline
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                worker["name"],
                worker["primary_skill"],
                json.dumps(worker["skills"]),
                worker["category"],
                worker["city"],
                worker["area"],
                worker.get("experience_years", 0),
                worker.get("rating", 4.5),
                1 if worker.get("is_available", True) else 0,
                worker.get("phone_type", "smartphone"),
                worker.get("preferred_language", "hi"),
                worker["hunar_headline"],
            ),
        )
        return int(cur.lastrowid)


def insert_job(job: dict[str, Any], db_path: Optional[Path] = None) -> int:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO jobs (
                job_title, category, required_skills_json,
                work_description, work_description_hi, city, locality,
                estimated_complexity, ivr_summary_hi
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job["job_title"],
                job["category"],
                json.dumps(job["required_skills"]),
                job["work_description"],
                job["work_description_hi"],
                job.get("city"),
                job.get("locality"),
                job["estimated_complexity"],
                job["ivr_summary_hi"],
            ),
        )
        return int(cur.lastrowid)


def get_job_by_id(job_id: int, db_path: Optional[Path] = None) -> Optional[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "job_title": row["job_title"],
            "category": row["category"],
            "required_skills": json.loads(row["required_skills_json"]),
            "work_description": row["work_description"],
            "work_description_hi": row["work_description_hi"],
            "city": row["city"],
            "locality": row["locality"],
            "estimated_complexity": row["estimated_complexity"],
            "ivr_summary_hi": row["ivr_summary_hi"],
        }


def list_jobs(db_path: Optional[Path] = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT 20").fetchall()
        return [
            {
                "id": row["id"],
                "job_title": row["job_title"],
                "category": row["category"],
                "required_skills": json.loads(row["required_skills_json"]),
                "work_description": row["work_description"],
                "work_description_hi": row["work_description_hi"],
                "city": row["city"],
                "locality": row["locality"],
                "estimated_complexity": row["estimated_complexity"],
                "ivr_summary_hi": row["ivr_summary_hi"],
            }
            for row in rows
        ]


def list_workers(db_path: Optional[Path] = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM workers ORDER BY id DESC").fetchall()
        return [_row_to_worker(r) for r in rows]
