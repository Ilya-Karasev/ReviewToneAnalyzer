from pathlib import Path

import torch
import torch.nn.functional as F
from transformers import AutoTokenizer, AutoModelForSequenceClassification

# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL_PATH = (
    PROJECT_ROOT
    / "rubert_results"
    / "exp_smoothed_weights_090"
    / "best_model"
)

MAX_LENGTH = 256

ID2LABEL = {
    0: "negative",
    1: "neutral",
    2: "positive",
}

LABEL2RU = {
    "negative": "Отрицательный",
    "neutral": "Нейтральный",
    "positive": "Положительный",
}

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# ============================================================
# MODEL LOADING
# ============================================================

def load_model():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Модель не найдена: {MODEL_PATH}"
        )

    tokenizer = AutoTokenizer.from_pretrained(
        str(MODEL_PATH),
        local_files_only=True,
    )

    model = AutoModelForSequenceClassification.from_pretrained(
        str(MODEL_PATH),
        local_files_only=True,
    )

    model.to(DEVICE)
    model.eval()

    return tokenizer, model

tokenizer, model = load_model()

# ============================================================
# TEXT PREPROCESSING
# ============================================================

def combine_text(text="", pros="", cons=""):
    """Объединение текстовых полей отзыва."""

    parts = []

    if text and text.strip():
        parts.append(text.strip())

    if pros and pros.strip():
        parts.append("Достоинства: " + pros.strip())

    if cons and cons.strip():
        parts.append("Недостатки: " + cons.strip())

    return "\n".join(parts)

# ============================================================
# SENTIMENT CLASSIFICATION
# ============================================================

def predict(text: str = "", pros: str = "", cons: str = "",) -> dict:
    """
    Определение тональности отзыва.

    Возвращает предсказанный класс и вероятности
    всех трёх классов.
    """

    combined_text = combine_text(text, pros, cons)

    if not combined_text:
        raise ValueError("Текст отзыва не должен быть пустым.")

    inputs = tokenizer(
        combined_text,
        truncation=True,
        max_length=MAX_LENGTH,
        return_tensors="pt",
    )

    inputs = {
        key: value.to(DEVICE)
        for key, value in inputs.items()
    }

    with torch.inference_mode():
        outputs = model(**inputs)
        probabilities = F.softmax(outputs.logits, dim=-1)[0]

    probabilities = probabilities.cpu().tolist()

    predicted_id = int(max(
        range(len(probabilities)),
        key=lambda index: probabilities[index],
    ))

    predicted_label = ID2LABEL[predicted_id]

    return {
        "label": predicted_label,
        "label_ru": LABEL2RU[predicted_label],
        "confidence": round(probabilities[predicted_id], 4),
        "probabilities": {
            ID2LABEL[index]: round(probability, 4)
            for index, probability in enumerate(probabilities)
        },
        "combined_text": combined_text,
    }

def predict_batch(reviews: list[dict]) -> list[dict]:
    """
    Пакетная классификация отзывов.
    Модель и токенизатор используются повторно.
    """

    texts = [
        combine_text(
            review.get("text", ""),
            review.get("pros", ""),
            review.get("cons", ""),
        )
        for review in reviews
    ]

    if any(not text for text in texts):
        raise ValueError("Список содержит пустой отзыв.")

    inputs = tokenizer(
        texts,
        truncation=True,
        max_length=MAX_LENGTH,
        padding=True,
        return_tensors="pt",
    )

    inputs = {
        key: value.to(DEVICE)
        for key, value in inputs.items()
    }

    with torch.inference_mode():
        outputs = model(**inputs)
        batch_probabilities = F.softmax(outputs.logits, dim=-1)

    results = []

    for text, probabilities_tensor in zip(texts, batch_probabilities):
        probabilities = probabilities_tensor.cpu().tolist()

        predicted_id = max(
            range(len(probabilities)),
            key=lambda index: probabilities[index],
        )

        predicted_label = ID2LABEL[predicted_id]

        results.append({
            "label": predicted_label,
            "label_ru": LABEL2RU[predicted_label],
            "confidence": round(probabilities[predicted_id], 4),
            "probabilities": {
                ID2LABEL[index]: round(probability, 4)
                for index, probability in enumerate(probabilities)
            },
            "combined_text": text,
        })

    return results