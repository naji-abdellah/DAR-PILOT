# RAG Evaluation (M3)

Methodology
-----------
- **Corpus**: 12 controlled synthetic listings written in English (Casablanca/Marrakech/Rabat), defined in `scripts/eval_rag.py`; insertion order = stable ids 1-12. This is not the app's generated catalogue.
- **Embeddings**: `fastembed` default model (bge-small-en-v1.5, 384 dims) on CPU via ONNX Runtime.
- **Vector store**: SQLite table `rag_chunks` (chunk text + float32 embedding BLOB); cosine similarity computed in Python over all chunks.
- **Index**: rebuilt per chunk size; each listing is `title + description` chunked on whitespace.
- **Retrieval**: top-5 chunks; a listing is "retrieved" if it appears in the top-5.
- **Answer/refusal**: a question is refused when the top chunk's cosine similarity is below `DARPILOT_RAG_THRESHOLD` (default 0.60).
- **Hit**:
  - mapping question (expected id): hit if expected id in top-5 results;
  - refusal question (no expected id): hit if the answer is refused.

Evaluation set
--------------
34 questions (>= 30 required), defined in `scripts/eval_rag.py` and written
to `data/eval_questions.json` on each run:

| Kind | English | French | Total |
|------|---------|--------|-------|
| Mapping (an expected listing id) | 19 | 5 | 24 |
| Refusal (unrelated or nonsense, no expected id) | 10 | 0 | 10 |
| **Total** | **29** | **5** | **34** |

Run: `python scripts/eval_rag.py` (from the repo root, venv active).

Results
-------
| Chunk size | Hits | Questions | Hit rate |
|------------|------|-----------|----------|
| 60 words   | 32   | 34        | 94.1%    |
| 120 words  | 32   | 34        | 94.1%    |

By kind (both chunk sizes):

| Kind | Hits | Questions |
|------|------|-----------|
| Mapping | 24 | 24 |
| Refusal | 8 | 10 |

Re-run on 2026-12-12: same results, same two misses.

Both chunk sizes give the same hit rate because every listing description is
short (< 60 words), so each listing is a single chunk regardless of chunk
size. With longer descriptions the chunk size would matter more.

Misses (2, both borderline refusal cases):
- "university enrollment Morocco" -> top score 0.600 after rounding (not refused: at or above the 0.60 threshold)
- "hotel booking Agadir" -> top score 0.623 (not refused)

These sit right at the refusal threshold, showing the threshold is a real
tuning knob: raising it reduces false positives on unrelated queries but
risks refusing legitimate low-score matches. The 0.60 default keeps the demo
usable while refusing clearly unrelated queries.

Notes
-----
- **Limits:** the mapping questions are short keyword queries close to the
  listing titles, over only 12 listings, so 24/24 is an easy result; it shows
  the pipeline works, not how retrieval behaves on a large or messy catalogue.
  The 10 refusal questions are all English.
- fastembed downloads the embedding model (~100 MB) into a cache on first use; no PyTorch/GPU required, fits the 8 GB RAM / no-GPU constraint.
- All data is synthetic; no real names, phone numbers, or listings are used.
