import json
from pathlib import Path
from app.ml.classifier import predict_batch

PROJECT_ROOT = Path(__file__).resolve().parents[3]
INPUT_PATH = PROJECT_ROOT / "wb_reviews.json"
OUTPUT_PATH = PROJECT_ROOT / "wb_classified_reviews.json"

def main():
    if not INPUT_PATH.exists():
        print(f"Файл не найден: {INPUT_PATH}")
        return

    print("Загружаем отзывы Wildberries...")

    data = json.loads(
        INPUT_PATH.read_text(encoding="utf-8")
    )

    reviews = data.get("reviews", [])

    # Оставляем отзывы, содержащие хотя бы одно
    # текстовое поле, используемое моделью.
    text_reviews = [
        review
        for review in reviews
        if any(
            review.get(field, "").strip()
            for field in ("text", "pros", "cons")
        )
    ]

    if not text_reviews:
        print("Нет отзывов для классификации.")
        return

    print(f"Всего карточек: {len(reviews)}")
    print(f"Текстовых отзывов: {len(text_reviews)}")

    print("\nЗапускаем RuBERT...")

    predictions = predict_batch(text_reviews)

    classified_reviews = []

    for review, prediction in zip(text_reviews, predictions):
        result = {
            **review,
            "sentiment": prediction["label"],
            "sentiment_ru": prediction["label_ru"],
            "confidence": prediction["confidence"],
            "probabilities": prediction["probabilities"],
            "combined_text": prediction["combined_text"],
        }

        classified_reviews.append(result)

    output_data = {
        "product_id": data["product_id"],
        "name": data["name"],
        "reviews_count": len(reviews),
        "classified_count": len(classified_reviews),
        "reviews": classified_reviews,
    }

    OUTPUT_PATH.write_text(
        json.dumps(
            output_data,
            ensure_ascii=False,
            indent=4
        ),
        encoding="utf-8"
    )

    print("\n" + "=" * 60)
    print("РЕЗУЛЬТАТЫ КЛАССИФИКАЦИИ")
    print("=" * 60)

    print(f"Товар: {data['name']}")
    print(f"Артикул: {data['product_id']}")
    print(f"Обработано отзывов: {len(classified_reviews)}")

    for index, review in enumerate(classified_reviews, start=1):
        print("\n" + "-" * 60)
        print(f"Отзыв №{index}")
        print(f"Автор: {review['author']}")
        print(f"Оценка Wildberries: {review['rating']}")
        print(f"Тональность RuBERT: {review['sentiment_ru']}")
        print(f"Уверенность: {review['confidence']:.2%}")

        print("Вероятности:")
        for label, probability in review["probabilities"].items():
            print(f"  {label}: {probability:.2%}")

        print(f"Текст: {review['combined_text']}")

    print("\n" + "=" * 60)
    print("ИТОГОВОЕ РАСПРЕДЕЛЕНИЕ")
    print("=" * 60)

    for label in ("negative", "neutral", "positive"):
        count = sum(
            1 for review in classified_reviews
            if review["sentiment"] == label
        )

        print(f"{label}: {count}")

    print(f"\nРезультаты сохранены: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()