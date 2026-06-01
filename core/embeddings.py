"""
embeddings.py
Local sentence embeddings using sentence-transformers.
Used for semantic similarity — e.g. matching resume skills to JD requirements
beyond simple keyword overlap.

Model: all-MiniLM-L6-v2 (22MB, fast, zero-cost, runs fully offline)
Downloads automatically on first use to ~/.cache/huggingface/
"""

import logging
import numpy as np
from functools import lru_cache
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

MODEL_NAME = "all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def _get_model() -> SentenceTransformer:
    """Load model once and cache in memory for the process lifetime."""
    logger.info(f"Loading embedding model: {MODEL_NAME}")
    return SentenceTransformer(MODEL_NAME)


def embed(texts: list[str]) -> np.ndarray:
    """
    Embed a list of strings into dense vectors.

    Args:
        texts: List of strings to embed.

    Returns:
        numpy array of shape (len(texts), 384)
    """
    model = _get_model()
    return model.encode(texts, convert_to_numpy=True, show_progress_bar=False)


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Cosine similarity between two vectors. Returns float in [-1, 1]."""
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


def skill_match_score(resume_skills: list[str], jd_skills: list[str]) -> float:
    """
    Semantic skill match score between resume and JD skill lists.
    Returns a float 0.0–1.0.

    Uses max-similarity per JD skill (each JD skill matched to its
    closest resume skill), then averages across all JD skills.
    This handles synonyms: "FastAPI" ~ "REST API development".

    Args:
        resume_skills: Skills extracted from the resume.
        jd_skills:     Skills required by the job description.

    Returns:
        Match score between 0.0 (no match) and 1.0 (perfect match).
    """
    if not resume_skills or not jd_skills:
        return 0.0

    resume_vecs = embed(resume_skills)   # shape: (n_resume, 384)
    jd_vecs     = embed(jd_skills)       # shape: (n_jd, 384)

    scores = []
    for jd_vec in jd_vecs:
        # Similarity of this JD skill vs every resume skill
        sims = [cosine_similarity(jd_vec, rv) for rv in resume_vecs]
        scores.append(max(sims))  # Best match for this JD skill

    return float(np.mean(scores))


def find_top_matching_skills(
    resume_skills: list[str],
    jd_skills: list[str],
    top_k: int = 5,
) -> list[tuple[str, str, float]]:
    """
    For each JD skill, find the best-matching resume skill.
    Returns top_k (jd_skill, resume_skill, similarity_score) triples.

    Useful for ProfileAnalyzerAgent to surface which resume skills
    semantically cover which JD requirements.

    Args:
        resume_skills: Skills from resume.
        jd_skills:     Skills from job description.
        top_k:         Number of top matches to return.

    Returns:
        List of (jd_skill, resume_skill, score) sorted by score desc.
    """
    if not resume_skills or not jd_skills:
        return []

    resume_vecs = embed(resume_skills)
    jd_vecs     = embed(jd_skills)

    matches = []
    for jd_skill, jd_vec in zip(jd_skills, jd_vecs):
        sims = [(cosine_similarity(jd_vec, rv), rs)
                for rv, rs in zip(resume_vecs, resume_skills)]
        best_score, best_resume_skill = max(sims, key=lambda x: x[0])
        matches.append((jd_skill, best_resume_skill, round(best_score, 3)))

    matches.sort(key=lambda x: x[2], reverse=True)
    return matches[:top_k]