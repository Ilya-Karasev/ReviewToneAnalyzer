import re
import json
from pathlib import Path
from urllib.parse import urlparse
from app.parsers.wb.fetch_wb_reviews import (
    fetch_reviews_page,
    show_product_report
)
from app.parsers.wb.parse_wb_reviews import (
    parse_reviews,
    save_reviews,
    HTML_PATH,
    JSON_PATH
)
from app.ml.classifier import predict_batch

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CLASSIFIED_JSON_PATH = PROJECT_ROOT / "wb_classified_reviews.json"

def extract_product_id(url: str) -> str:
    """
    Извлекает артикул товара Wildberries из ссылки.
    """

    parsed_url = urlparse(url.strip())
    hostname = parsed_url.hostname or ""

    if not (
        hostname == "wildberries.ru"
        or hostname.endswith(".wildberries.ru")
    ):
        raise ValueError("Указана ссылка не на Wildberries.")

    match = re.search(r"/catalog/(\d+)", parsed_url.path)

    if not match:
        raise ValueError(
            "Не удалось определить артикул товара из ссылки."
        )

    return match.group(1)

def classify_reviews(data: dict) -> dict:
    """
    Классифицирует отзывы с помощью RuBERT.
    Сохраняет исходные индексы карточек для сопоставления
    результатов с отзывами на странице Wildberries.
    """

    reviews = data["reviews"]

    # Сохраняем исходный индекс каждого отзыва.
    text_reviews = [
        (index, review)
        for index, review in enumerate(reviews)
        if any(
            review.get(field, "").strip()
            for field in ("text", "pros", "cons")
        )
    ]

    print(f"\nВсего карточек отзывов: {len(reviews)}")
    print(f"Отзывов с текстом: {len(text_reviews)}")

    if not text_reviews:
        print("Нет текстовых отзывов для классификации.")

        return {
            **data,
            "classified_reviews_count": 0,
            "classified_reviews": []
        }

    # Передаём модели только сами отзывы.
    predictions = predict_batch([
        review for _, review in text_reviews
    ])

    classified_reviews = []

    for (review_index, review), prediction in zip(
        text_reviews,
        predictions
    ):
        classified_review = {
            **review,
            "review_index": review_index,
            "sentiment": prediction["label"],
            "sentiment_ru": prediction["label_ru"],
            "confidence": prediction["confidence"],
            "probabilities": prediction["probabilities"],
            "combined_text": prediction["combined_text"]
        }

        classified_reviews.append(classified_review)

    return {
        **data,
        "classified_reviews_count": len(classified_reviews),
        "classified_reviews": classified_reviews
    }

def save_classified_reviews(data: dict) -> None:
    """
    Сохраняет классифицированные отзывы в JSON.
    """

    with open(
        CLASSIFIED_JSON_PATH,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=4
        )

    print(
        f"\nРезультаты классификации сохранены: "
        f"{CLASSIFIED_JSON_PATH}"
    )


def create_product_report(data: dict) -> dict:
    """
    Формирует сводный отчёт по товару.
    """

    reviews = data["classified_reviews"]
    total = len(reviews)

    counts = {
        "positive": 0,
        "neutral": 0,
        "negative": 0
    }

    for review in reviews:
        sentiment = review.get("sentiment")

        if sentiment in counts:
            counts[sentiment] += 1

    percentages = {
        sentiment: round(
            count / total * 100, 2
        ) if total else 0
        for sentiment, count in counts.items()
    }

    return {
        "product_id": data["product_id"],
        "product_name": data["name"],
        "total_reviews": len(data["reviews"]),
        "classified_reviews_count": total,
        "sentiment_counts": counts,
        "sentiment_percentages": percentages
    }


def print_statistics(data: dict) -> None:
    """
    Выводит сводную статистику классификации.
    """

    report = create_product_report(data)

    print("\n" + "=" * 55)
    print("РЕЗУЛЬТАТЫ КЛАССИФИКАЦИИ")
    print("=" * 55)

    print(f"Товар: {report['product_name']}")
    print(f"Артикул: {report['product_id']}")
    print(f"Всего карточек отзывов: {report['total_reviews']}")
    print(
        f"Обработано отзывов: "
        f"{report['classified_reviews_count']}"
    )

    labels = {
        "positive": "Положительные",
        "neutral": "Нейтральные",
        "negative": "Отрицательные"
    }

    for sentiment, label in labels.items():
        count = report["sentiment_counts"][sentiment]
        percentage = report["sentiment_percentages"][sentiment]

        print(f"{label}: {count} ({percentage:.2f}%)")

    return report


def process_product(url: str) -> None:
    """
    Выполняет полный цикл обработки одного товара.
    """

    try:
        product_id = extract_product_id(url)
    except ValueError as error:
        print(f"\nОшибка: {error}")
        return

    print(f"\nАртикул товара: {product_id}")

    # 1. Получение HTML
    print("\n[1/5] Получение страницы отзывов...")

    fetch_result = fetch_reviews_page(
        product_id,
        headless=False
    )

    if fetch_result == "error":
        print("Не удалось получить страницу отзывов.")
        return

    if fetch_result == "empty":
        print("У товара отсутствуют отзывы.")
    elif fetch_result == "success":
        print("Страница отзывов успешно получена.")
    else:
        print(
            f"Неизвестный результат получения страницы: "
            f"{fetch_result}"
        )
        return

    # 2. Парсинг HTML
    print("\n[2/5] Извлечение отзывов...")

    html = HTML_PATH.read_text(encoding="utf-8")
    reviews_data = parse_reviews(html, product_id)

    if not reviews_data["reviews"]:
        print("Карточки отзывов отсутствуют.")

    save_reviews(reviews_data, JSON_PATH)

    # 3. Классификация
    print("\n[3/5] Классификация отзывов...")

    classified_data = classify_reviews(reviews_data)

    # 4. Сохранение результатов
    print("\n[4/5] Сохранение результатов...")

    save_classified_reviews(classified_data)

    # 5. Формирование отчёта
    print("\n[5/5] Формирование сводного отчёта...")

    report = print_statistics(classified_data)

    print("\nОбработка товара завершена.")

    # Повторное открытие страницы с отчётом
    show_product_report(product_id, report)

def main():
    print("=" * 55)
    print("АНАЛИЗ ОТЗЫВОВ WILDBERRIES С ПОМОЩЬЮ RUBERT")
    print("=" * 55)

    while True:
        print("\n" + "-" * 55)

        url = input(
            "\nВведите ссылку на товар Wildberries "
            "(Enter для выхода): "
        ).strip()

        if not url:
            print("\nРабота программы завершена.")
            break

        process_product(url)

if __name__ == "__main__":
    main()