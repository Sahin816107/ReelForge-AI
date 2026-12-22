"""CPU semantic features. No transcript leaves the worker."""

from functools import lru_cache
import os
import numpy as np

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
ANCHORS = {
    "Question and answer": "A question that the audience wants answered, followed by a clear explanation.",
    "Personal story": "I remember when it happened to me. At first we struggled, and then everything changed.",
    "Emotional language": "An emotionally moving experience. I felt joy, surprise or heartbreak.",
    "Humor": "Everyone laughed at a funny joke with a surprising punchline.",
    "Practical lesson": "A useful tip. Here is how to do this step by step, and why it works.",
    "Insight": "The most important lesson is a surprising fact that changed how I think.",
}


@lru_cache(1)
def model():
    import onnxruntime as ort
    from tokenizers import Tokenizer
    from huggingface_hub import hf_hub_download

    def file(name):
        return hf_hub_download(
            MODEL, name, revision=REV, local_files_only=os.getenv("OFFLINE") == "1"
        )

    tok = Tokenizer.from_file(file("tokenizer.json"))
    tok.enable_padding()
    tok.enable_truncation(max_length=128)
    settings = ort.SessionOptions()
    settings.intra_op_num_threads = 2
    settings.inter_op_num_threads = 1
    return tok, ort.InferenceSession(
        file("onnx/model_quint8_avx2.onnx"),
        sess_options=settings,
        providers=["CPUExecutionProvider"],
    )


def embed(strings):
    tok, session = model()
    out = []
    for start in range(0, len(strings), 32):
        batch = tok.encode_batch(strings[start : start + 32])
        ids = np.asarray([b.ids for b in batch], dtype=np.int64)
        weights = np.asarray([b.attention_mask for b in batch], dtype=np.int64)
        hidden = session.run(
            None,
            dict(
                input_ids=ids, attention_mask=weights, token_type_ids=np.zeros_like(ids)
            ),
        )[0]
        pooled = (hidden * weights[:, :, None]).sum(1) / weights.sum(
            1, keepdims=True
        ).clip(1)
        out.append(pooled / np.linalg.norm(pooled, axis=1, keepdims=True).clip(1e-7))
    return np.concatenate(out)


def analyze(cues, lang):
    if not cues or lang != "en" or os.getenv("SEMANTICS", "1") == "0":
        return None
    try:
        vectors = embed(
            list(ANCHORS.values())
            + [
                " ".join(q["text"] for q in cues[i : i + 4])
                for i in range(0, len(cues), 4)
            ]
        )
        return vectors[: len(ANCHORS)], vectors[len(ANCHORS) :]
    except Exception as exc:
        print(
            "Semantic model unavailable. Continuing with lexical ranking.",
            type(exc).__name__,
            flush=True,
        )
        return None


def feature(semantic, l, r):
    anchors, docs = semantic
    block = docs[l // 4 : (r + 3) // 4]
    if not len(block):
        return 0, ""
    centroid = block.mean(axis=0)
    coherence = float(np.linalg.norm(centroid))
    similarities = anchors @ centroid / max(1e-6, coherence)
    best = int(similarities.argmax())
    score = max(0, min(1, float(similarities[best]) * 1.8))
    return score * 0.65 + 0.35 * coherence, list(ANCHORS)[
        best
    ] if score > 0.55 else "Topic continuity"
