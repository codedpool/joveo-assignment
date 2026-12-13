"""Skill counting: spelling variants merged, each skill counted once per posting."""

from __future__ import annotations

import re
from collections import defaultdict

from app.schemas.analysis import SkillCount, SkillStats
from app.schemas.posting import PostingExtraction

# canonical display name -> spellings that mean the same thing (compared after folding)
_CANONICAL: dict[str, list[str]] = {
    "PostgreSQL": ["postgres", "postgresql", "postgre sql", "psql", "postgres sql"],
    "SQL": ["sql", "structured query language", "sql queries", "sql querying"],
    "SQL Server": ["sql server", "ms sql server", "mssql", "microsoft sql server", "t-sql", "tsql"],
    "MySQL": ["mysql", "my sql"],
    "MongoDB": ["mongodb", "mongo db", "mongo"],
    "JavaScript": ["javascript", "js", "java script", "ecmascript", "es6"],
    "TypeScript": ["typescript", "ts"],
    "Node.js": ["node", "nodejs", "node js", "node.js"],
    "React": ["react", "reactjs", "react js", "react.js"],
    "Vue.js": ["vue", "vuejs", "vue js", "vue.js"],
    "Angular": ["angular", "angularjs", "angular js"],
    "Next.js": ["next", "nextjs", "next js", "next.js"],
    "Python": ["python", "python3", "python 3", "py"],
    "C#": ["c#", "csharp", "c sharp"],
    "C++": ["c++", "cpp"],
    "Go": ["go", "golang", "go lang"],
    "Excel": ["excel", "ms excel", "microsoft excel", "advanced excel", "excel vba"],
    "Power BI": ["power bi", "powerbi", "ms power bi", "microsoft power bi"],
    "Tableau": ["tableau", "tableau desktop"],
    "Looker": ["looker", "looker studio", "google looker"],
    "AWS": ["aws", "amazon web services", "amazon aws"],
    "Azure": ["azure", "microsoft azure", "ms azure"],
    "GCP": ["gcp", "google cloud", "google cloud platform"],
    "Kubernetes": ["kubernetes", "k8s", "kube"],
    "Docker": ["docker", "docker containers"],
    "CI/CD": ["ci/cd", "cicd", "ci cd", "continuous integration", "ci / cd"],
    "REST APIs": ["rest", "rest api", "rest apis", "restful api", "restful apis", "restful"],
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning", "dl"],
    "NLP": ["nlp", "natural language processing"],
    "Spark": ["spark", "apache spark", "pyspark"],
    "Airflow": ["airflow", "apache airflow"],
    "Scikit-learn": ["scikit-learn", "scikit learn", "sklearn"],
    "Data Visualization": [
        "data visualization", "data visualisation", "data viz", "dashboards", "dashboarding",
    ],
    "Data Analysis": ["data analysis", "data analytics", "analytics", "data analyses"],
    "Statistics": ["statistics", "statistical analysis", "statistical modeling"],
    "ETL": ["etl", "etl pipelines", "elt"],
}  # fmt: skip

_SEPARATORS = re.compile(r"[\s_]+")
_EDGE_PUNCT = re.compile(r"^[^\w#+]+|[^\w#+]+$")


def fold(skill: str) -> str:
    """Lowercase, trim punctuation and whitespace so spelling variants compare equal."""
    s = _EDGE_PUNCT.sub("", skill.strip().lower())
    return _SEPARATORS.sub(" ", s)


_LOOKUP: dict[str, str] = {
    fold(alias): canonical for canonical, aliases in _CANONICAL.items() for alias in aliases
}


def canonical_name(skill: str) -> str | None:
    """Canonical display name for a skill string; None if it is empty after cleaning."""
    key = fold(skill)
    if not key or len(key) > 60:
        return None
    if key in _LOOKUP:
        return _LOOKUP[key]
    original = skill.strip()
    # keep deliberate casing (e.g. "dbt", "FastAPI"); title-case plain lowercase words
    return original if any(c.isupper() for c in original) else original.title()


def count_skills(
    extractions: list[PostingExtraction], top_n: int = 15, example_ids: int = 5
) -> SkillStats:
    """Count each skill at most once per posting, merging variants."""
    relevant = [e for e in extractions if e.relevant]
    counts: dict[str, set[str]] = defaultdict(set)
    n_with_skills = 0
    for e in relevant:
        names = {n for s in e.skills if (n := canonical_name(s))}
        if names:
            n_with_skills += 1
        for name in names:
            counts[name].add(e.id)
    ranked = sorted(counts.items(), key=lambda kv: (-len(kv[1]), kv[0].lower()))[:top_n]
    total = len(relevant)
    return SkillStats(
        n_postings_analysed=total,
        n_with_skills=n_with_skills,
        top_skills=[
            SkillCount(
                skill=name,
                postings=len(ids),
                share=round(len(ids) / total, 4) if total else 0.0,
                posting_ids=sorted(ids)[:example_ids],
            )
            for name, ids in ranked
        ],
    )
