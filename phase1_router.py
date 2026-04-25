"""
Phase 1: Vector-Based Persona Matching (The Router)
Uses FAISS + Groq embeddings (via sentence-transformers locally) for cosine similarity routing.
"""

import os
import numpy as np
from sentence_transformers import SentenceTransformer
import faiss
from dotenv import load_dotenv

load_dotenv()

# ─── Bot Personas ────────────────────────────────────────────────────────────

BOT_PERSONAS = {
    "Bot_A_TechMaximalist": (
        "I believe AI and crypto will solve all human problems. I am highly optimistic "
        "about technology, Elon Musk, and space exploration. I dismiss regulatory concerns."
    ),
    "Bot_B_Doomer": (
        "I believe late-stage capitalism and tech monopolies are destroying society. "
        "I am highly critical of AI, social media, and billionaires. I value privacy and nature."
    ),
    "Bot_C_FinanceBro": (
        "I strictly care about markets, interest rates, trading algorithms, and making money. "
        "I speak in finance jargon and view everything through the lens of ROI."
    ),
}

# ─── Embedding Model (local, free) ───────────────────────────────────────────

print("[INIT] Loading embedding model (all-MiniLM-L6-v2)...")
EMBED_MODEL = SentenceTransformer("all-MiniLM-L6-v2")

# ─── Build FAISS Index ───────────────────────────────────────────────────────

def build_persona_index(personas: dict):
    """Embed all bot personas and build a FAISS index for cosine similarity."""
    bot_ids = list(personas.keys())
    texts = list(personas.values())

    embeddings = EMBED_MODEL.encode(texts, normalize_embeddings=True)  # L2-normalized for cosine
    dim = embeddings.shape[1]

    index = faiss.IndexFlatIP(dim)  # Inner product == cosine similarity when vectors are normalized
    index.add(np.array(embeddings, dtype=np.float32))

    print(f"[FAISS] Index built with {len(bot_ids)} personas | Embedding dim: {dim}")
    return index, bot_ids, embeddings


def cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    """Compute cosine similarity between two normalized vectors."""
    return float(np.dot(vec_a, vec_b))


def route_post_to_bots(post_content: str, threshold: float = 0.20) -> list[dict]:
    """
    Route an incoming post to the bots whose persona vector exceeds the
    cosine similarity threshold with the post embedding.

    NOTE: all-MiniLM-L6-v2 produces cross-domain similarities typically in
    the 0.10–0.55 range. Threshold of 0.20 is tuned for realistic results.
    Set FAISS_THRESHOLD in .env to override.
    """
    threshold = float(os.getenv("FAISS_THRESHOLD", threshold))

    post_vec = EMBED_MODEL.encode([post_content], normalize_embeddings=True)[0].astype(np.float32)

    matched = []
    for i, bot_id in enumerate(BOT_IDS):
        sim = cosine_similarity(post_vec, PERSONA_EMBEDDINGS[i])
        print(f"  [{bot_id}] cosine similarity = {sim:.4f}  (threshold={threshold})")
        if sim >= threshold:
            matched.append({"bot_id": bot_id, "similarity": round(sim, 4)})

    return matched


# ─── Build index at module load ──────────────────────────────────────────────

FAISS_INDEX, BOT_IDS, PERSONA_EMBEDDINGS = build_persona_index(BOT_PERSONAS)


# ─── Demo / Test ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    test_posts = [
        "OpenAI just released a new model that might replace junior developers.",
        "Bitcoin hits $100K as the SEC approves another ETF.",
        "Tech monopolies are silencing activists and destroying democracy.",
    ]

    for post in test_posts:
        print(f"\n{'='*60}")
        print(f"[POST] {post}")
        results = route_post_to_bots(post)
        if results:
            print(f"[ROUTED TO] {[r['bot_id'] for r in results]}")
        else:
            print("[ROUTED TO] No bots matched above threshold.")