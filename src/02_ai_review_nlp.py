"""Stage 2 (AI #1): Pretrained multilingual NLP for review sentiment & complaint themes.

Uses two lightweight pretrained Hugging Face models (no extra training data needed):
1. Sentiment: `lxyuan/distilbert-base-multilingual-cased-sentiments-student`
2. Complaint themes (semantic similarity + Portuguese keyword tie-breaker):
   `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`

Outputs `data/processed/dim_review_enriched.csv`.
"""

from pathlib import Path
import os
import re
import time

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

SENTIMENT_MODEL_NAME = "lxyuan/distilbert-base-multilingual-cased-sentiments-student"
EMBEDDING_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

BATCH_SIZE = 128
MAX_LENGTH = 64

# Rich Portuguese prototype descriptions for zero-shot semantic theme matching
COMPLAINT_PROTOTYPES = {
    "Late / Missing Delivery": (
        "Pedido atrasado, demorou muito para chegar, produto não foi entregue, "
        "não recebi o pedido, prazo de entrega vencido, correios atrasaram a entrega."
    ),
    "Damaged / Wrong Item": (
        "Produto veio quebrado, avariado, danificado, embalagem rasgada, "
        "produto errado, cor diferente, tamanho errado, faltando peças, pedido incompleto."
    ),
    "Poor Product Quality": (
        "Produto de péssima qualidade, material fraco, apresentou defeito, "
        "não funciona, parou de funcionar, diferente da foto do anúncio, falsificado."
    ),
    "Seller / Communication Issue": (
        "Vendedor não responde, péssimo atendimento, loja cancelou o pedido, "
        "sem nota fiscal, dificuldade para trocar ou pedir reembolso, falta de suporte."
    ),
    "Other / General": (
        "Insatisfação geral com a compra, frete muito caro, preço alto, comentário diverso."
    ),
}

# Lightweight domain keyword boosts (Portuguese) to sharpen borderline embeddings
KEYWORD_PATTERNS = {
    "Late / Missing Delivery": re.compile(
        r"\b(atras\w*|demor\w*|n[aã]o\s+(receb\w*|cheg\w*|entreg\w*)|prazo|correios|extravi\w*)\b",
        re.IGNORECASE,
    ),
    "Damaged / Wrong Item": re.compile(
        r"\b(quebrad\w*|danificad\w*|avariad\w*|errad\w*|faltando|incomplet\w*|trocad\w*|veio\s+outr\w*)\b",
        re.IGNORECASE,
    ),
    "Poor Product Quality": re.compile(
        r"\b(defeit\w*|qualidade|n[aã]o\s+funciona\w*|estragad\w*|fr[aá]gil|falsificad\w*|diferente\s+da\s+foto)\b",
        re.IGNORECASE,
    ),
    "Seller / Communication Issue": re.compile(
        r"\b(vendedor|atendimento|nota\s+fiscal|reembolso|estorno|cancel\w*|suporte|contato|responder)\b",
        re.IGNORECASE,
    ),
}


def run_sentiment_inference(texts: list[str]) -> tuple[list[str], list[float]]:
    """Run length-sorted batched CPU sentiment classification with pretrained DistilBERT."""
    print(f"Loading sentiment model: {SENTIMENT_MODEL_NAME}", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(SENTIMENT_MODEL_NAME)
    model = AutoModelForSequenceClassification.from_pretrained(SENTIMENT_MODEL_NAME)
    model.eval()

    id2label = {int(k): v.capitalize() for k, v in model.config.id2label.items()}
    total = len(texts)
    order = sorted(range(total), key=lambda idx: len(texts[idx]))
    labels_out = [""] * total
    confs_out = [0.0] * total

    start = time.time()
    with torch.inference_mode():
        for i in range(0, total, BATCH_SIZE):
            batch_ids = order[i : i + BATCH_SIZE]
            batch = [texts[idx] for idx in batch_ids]
            enc = tokenizer(
                batch,
                padding=True,
                truncation=True,
                max_length=MAX_LENGTH,
                return_tensors="pt",
            )
            logits = model(**enc).logits
            probs = F.softmax(logits, dim=-1)
            conf, pred_ids = torch.max(probs, dim=-1)
            for orig_idx, p_id, c_val in zip(batch_ids, pred_ids.tolist(), conf.tolist()):
                labels_out[orig_idx] = id2label[int(p_id)]
                confs_out[orig_idx] = round(float(c_val), 4)

            done = min(i + BATCH_SIZE, total)
            if done % (BATCH_SIZE * 25) == 0 or done == total:
                elapsed = time.time() - start
                print(f"  Sentiment progress: {done:,}/{total:,} ({elapsed:.1f}s)", flush=True)

    return labels_out, confs_out


def mean_pool(last_hidden_state: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
    mask = attention_mask.unsqueeze(-1).expand(last_hidden_state.size()).float()
    summed = torch.sum(last_hidden_state * mask, dim=1)
    counts = torch.clamp(mask.sum(dim=1), min=1e-9)
    return F.normalize(summed / counts, p=2, dim=-1)


def encode_texts(
    texts: list[str], tokenizer: AutoTokenizer, model: AutoModel, label: str
) -> np.ndarray:
    total = len(texts)
    order = sorted(range(total), key=lambda idx: len(texts[idx]))
    embeddings_ordered = []
    start = time.time()
    with torch.inference_mode():
        for i in range(0, total, BATCH_SIZE):
            batch_ids = order[i : i + BATCH_SIZE]
            batch = [texts[idx] for idx in batch_ids]
            enc = tokenizer(
                batch,
                padding=True,
                truncation=True,
                max_length=MAX_LENGTH,
                return_tensors="pt",
            )
            out = model(**enc)
            emb = mean_pool(out.last_hidden_state, enc["attention_mask"])
            embeddings_ordered.append(emb.cpu().numpy())

            done = min(i + BATCH_SIZE, total)
            if total > 500 and (done % (BATCH_SIZE * 20) == 0 or done == total):
                elapsed = time.time() - start
                print(f"  {label} progress: {done:,}/{total:,} ({elapsed:.1f}s)", flush=True)

    stacked = np.vstack(embeddings_ordered)
    result = np.empty_like(stacked)
    for pos, orig_idx in enumerate(order):
        result[orig_idx] = stacked[pos]
    return result


def classify_complaint_themes(texts: list[str]) -> tuple[list[str], list[float]]:
    """Assign complaint themes via multilingual semantic similarity + keyword boost."""
    print(f"\nLoading embedding model: {EMBEDDING_MODEL_NAME}")
    tokenizer = AutoTokenizer.from_pretrained(EMBEDDING_MODEL_NAME)
    model = AutoModel.from_pretrained(EMBEDDING_MODEL_NAME)
    model.eval()

    theme_names = list(COMPLAINT_PROTOTYPES.keys())
    prototype_texts = [COMPLAINT_PROTOTYPES[k] for k in theme_names]

    proto_emb = encode_texts(prototype_texts, tokenizer, model, "Prototypes")
    text_emb = encode_texts(texts, tokenizer, model, "Complaint embeddings")

    # Cosine similarity matrix: (N, 5)
    sim_matrix = text_emb @ proto_emb.T

    # Add modest keyword boost (+0.12) when explicit Portuguese domain keywords match
    for idx, text in enumerate(texts):
        for col_idx, theme in enumerate(theme_names):
            pattern = KEYWORD_PATTERNS.get(theme)
            if pattern and pattern.search(text):
                sim_matrix[idx, col_idx] += 0.12

    best_indices = np.argmax(sim_matrix, axis=1)
    best_scores = np.max(sim_matrix, axis=1)

    themes_out = [theme_names[i] for i in best_indices]
    scores_out = [round(float(s), 4) for s in best_scores]
    return themes_out, scores_out


def run_review_nlp() -> None:
    torch.set_num_threads(min(16, torch.get_num_threads()))
    in_path = PROCESSED_DIR / "reviews_clean.csv"
    print(f"Loading cleaned reviews from {in_path}...")
    df = pd.read_csv(in_path)

    df["ai_sentiment"] = "No Comment"
    df["sentiment_confidence"] = np.nan
    df["complaint_theme"] = "No Comment"
    df["theme_similarity"] = np.nan

    comment_mask = (df["has_comment"] == 1) & df["full_review_text"].notna()
    comment_indices = df.index[comment_mask].tolist()
    comment_texts = df.loc[comment_indices, "full_review_text"].astype(str).tolist()
    print(f"Total reviews: {len(df):,} | Reviews with comments: {len(comment_texts):,}\n")

    # 1. Sentiment classification for all reviews with comments
    sentiments, confs = run_sentiment_inference(comment_texts)
    df.loc[comment_indices, "ai_sentiment"] = sentiments
    df.loc[comment_indices, "sentiment_confidence"] = confs

    # 2. Complaint theme tagging for actual low/mixed-score reviews (review_score <= 3)
    df.loc[comment_mask, "complaint_theme"] = "No Complaint (Positive/Neutral)"
    complaint_mask = comment_mask & (df["review_score"] <= 3)
    complaint_indices = df.index[complaint_mask].tolist()
    complaint_texts = df.loc[complaint_indices, "full_review_text"].astype(str).tolist()
    print(f"\nTagging complaint themes on {len(complaint_texts):,} negative/low-score reviews...")

    themes, theme_scores = classify_complaint_themes(complaint_texts)
    df.loc[complaint_indices, "complaint_theme"] = themes
    df.loc[complaint_indices, "theme_similarity"] = theme_scores

    out_cols = [
        "review_id",
        "order_id",
        "review_score",
        "review_creation_date",
        "has_comment",
        "ai_sentiment",
        "sentiment_confidence",
        "complaint_theme",
        "theme_similarity",
    ]
    out_path = PROCESSED_DIR / "dim_review_enriched.csv"
    df[out_cols].to_csv(out_path, index=False)
    print(f"\nSaved {out_path.name} -> {len(df):,} rows, {len(out_cols)} cols")

    print("\n=== Stage 2 NLP Validation Summary ===")
    print("\nAI Sentiment Distribution (Reviews with Comments):")
    print(df.loc[comment_mask, "ai_sentiment"].value_counts().to_string())

    print("\nComplaint Theme Distribution (Negative / Low-Score Reviews):")
    print(df.loc[complaint_mask, "complaint_theme"].value_counts().to_string())

    print("\nSample Classified Negative Reviews:")
    sample = df.loc[
        complaint_mask,
        ["review_score", "ai_sentiment", "complaint_theme", "full_review_text"],
    ].head(6)
    for _, row in sample.iterrows():
        snippet = str(row["full_review_text"]).replace("\n", " ")[:90]
        print(
            f"  [Score {row['review_score']} | {row['ai_sentiment']} | "
            f"{row['complaint_theme']}] {snippet}"
        )


if __name__ == "__main__":
    run_review_nlp()
