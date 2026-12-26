"""Hybrid RAG retrieval: BM25 + bge-m3 (Chroma), rank fusion, then reranking."""
import json
import re
from functools import lru_cache
from pathlib import Path

import chromadb
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

FAQ_FILE = Path(__file__).parent / "data" / "hospital_faqs.json"
EMBED_MODEL = "BAAI/bge-m3"
RERANK_MODEL = "BAAI/bge-reranker-v2-m3"
MIN_RERANK_SCORE = 0.3  # tune with your test questions
RRF_K = 60


def tokenize(text: str) -> list[str]:
    # \w would break Tamil vowel signs apart, so split on punctuation instead
    return [w for w in re.split(r"[\s.,?!;:()\"'/\-]+", text.lower()) if len(w) > 1]


@lru_cache(maxsize=1)
def load_models():
    return SentenceTransformer(EMBED_MODEL), CrossEncoder(RERANK_MODEL)


@lru_cache(maxsize=1)
def build_index(modified: float):
    """Rebuilt automatically whenever the FAQ file changes."""
    faqs = json.loads(FAQ_FILE.read_text(encoding="utf-8"))
    embedder, _ = load_models()

    words = [tokenize(" ".join([f["question"], f.get("question_en", ""), *f.get("keywords", [])]))
             for f in faqs]

    # One Tamil and one English passage for each FAQ
    passages, owners = [], []
    for number, f in enumerate(faqs):
        for q, a in (("question", "answer"), ("question_en", "answer_en")):
            if f.get(q) and f.get(a):
                passages.append(f"{f[q]} {f[a]}")
                owners.append(number)

    client = chromadb.EphemeralClient()
    client.get_or_create_collection("faqs")
    client.delete_collection("faqs")
    collection = client.create_collection("faqs", metadata={"hnsw:space": "cosine"})
    collection.add(ids=[str(i) for i in range(len(passages))],
                   embeddings=embedder.encode(passages, normalize_embeddings=True).tolist())

    return faqs, words, BM25Okapi(words), passages, owners, collection


def search_knowledge_base(customer_question: str):
    query = customer_question.strip()
    if not query:
        return None

    faqs, words, bm25, passages, owners, collection = build_index(FAQ_FILE.stat().st_mtime)
    embedder, reranker = load_models()

    # Keyword ranking (only FAQs that share a word with the question)
    tokens = tokenize(query)
    scores = bm25.get_scores(tokens)
    keyword_rank = sorted((i for i in range(len(faqs)) if set(tokens) & set(words[i])),
                          key=lambda i: scores[i], reverse=True)

    # Meaning ranking
    hits = collection.query(
        query_embeddings=embedder.encode([query], normalize_embeddings=True).tolist(),
        n_results=min(20, len(passages)))
    meaning_rank = list(dict.fromkeys(owners[int(i)] for i in hits["ids"][0]))

    # Reciprocal Rank Fusion
    fused = {}
    for ranking in (keyword_rank, meaning_rank):
        for position, number in enumerate(ranking, 1):
            fused[number] = fused.get(number, 0) + 1 / (RRF_K + position)
    candidates = sorted(fused, key=fused.get, reverse=True)[:4]

    pairs = [(number, passages[i]) for number in candidates
             for i, owner in enumerate(owners) if owner == number]
    if not pairs:
        return None
    ratings = reranker.predict([(query, text) for _, text in pairs])
    score, number = max((float(r), n) for r, (n, _) in zip(ratings, pairs))

    if score < MIN_RERANK_SCORE:
        return None  # app.py gives the "not available" reply

    faq = faqs[number]
    return {"category": faq["category"], "question": faq["question"],
            "answer": faq["answer"], "answer_en": faq.get("answer_en"),
            "source_id": faq.get("id"), "relevance_score": round(score, 3)}


if __name__ == "__main__":
    # Downloads the models and lets you check scores before starting the server
    for question in ["How can I settle my charges?", "என் ரத்தப் பரிசோதனை முடிவுகள் எங்கே கிடைக்கும்?",
                     "What is the weather today?"]:
        found = search_knowledge_base(question)
        print(question, "->", (found["category"], found["relevance_score"]) if found else None)