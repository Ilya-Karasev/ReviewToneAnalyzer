import json
import re
from pathlib import Path
from bs4 import BeautifulSoup

PROJECT_ROOT = Path(__file__).resolve().parents[3]
HTML_PATH = PROJECT_ROOT / "wb_feedbacks.html"
JSON_PATH = PROJECT_ROOT / "wb_reviews.json"


def get_text(element):
    """Получение очищенного текста HTML-элемента."""

    if element is None:
        return ""

    return element.get_text(" ", strip=True)


def extract_author(card):
    """Извлечение автора отзыва."""

    author = card.select_one('meta[itemprop="author"]')

    if author:
        value = author.get("content")

        if value:
            return value.strip()

        name = author.select_one('[itemprop="name"]')

        if name:
            return get_text(name)

    return ""


def extract_date(card):
    """Извлечение даты отзыва."""

    date_element = card.select_one(".text--uozw6")

    if date_element:
        return get_text(date_element)

    return ""


def extract_rating(card):
    """Извлечение оценки отзыва."""

    stars = card.select_one(".stars-line")

    if stars is None:
        return None

    for class_name in stars.get("class", []):
        match = re.fullmatch(r"star([1-5])", class_name)

        if match:
            return int(match.group(1))

    return None


def extract_review_content(card):
    """
    Извлечение основного текста, достоинств,
    недостатков и комментария.
    """

    body = card.select_one('[itemprop="reviewBody"]')

    result = {
        "text": "",
        "pros": "",
        "cons": "",
        "comment": ""
    }

    if body is None:
        return result

    raw_text = body.get_text("\n", strip=True)

    pattern = r"(Достоинства|Недостатки|Комментарий)\s*:"

    parts = re.split(
        pattern,
        raw_text,
        flags=re.IGNORECASE
    )

    if len(parts) == 1:
        result["text"] = raw_text.strip()
        return result

    result["text"] = parts[0].strip()

    for i in range(1, len(parts) - 1, 2):
        field = parts[i].lower().strip()
        value = parts[i + 1].strip()

        if field == "достоинства":
            result["pros"] = value

        elif field == "недостатки":
            result["cons"] = value

        elif field == "комментарий":
            result["comment"] = value

    return result


def extract_categories(card):
    """Извлечение отдельных категорий плюсов товара."""

    categories = []

    for element in card.select(
        "ul.list--esLxA > li.item--TazCK"
    ):
        value = get_text(element)

        if value:
            categories.append(value.lower())

    return categories


def parse_reviews(html: str, product_id: str) -> dict:
    """
    Разбирает HTML и возвращает информацию о товаре
    и его отзывах.
    """

    soup = BeautifulSoup(html, "html.parser")

    product_title = ""

    title_element = soup.select_one(
        '[data-testid="product-line-name"]'
    )

    if title_element:
        product_title = get_text(title_element)

    cards = soup.select(
        '[data-testid="feedbacks-list-item"]'
    )

    reviews = []

    for card in cards:
        content = extract_review_content(card)

        review = {
            "author": extract_author(card),
            "date": extract_date(card),
            "rating": extract_rating(card),
            "text": content["text"],
            "pros": content["pros"],
            "cons": content["cons"],
            "comment": content["comment"],
            "categories": extract_categories(card)
        }

        reviews.append(review)

    return {
        "product_id": product_id,
        "name": product_title,
        "reviews_count": len(reviews),
        "reviews": reviews
    }


def save_reviews(data: dict, output_path: Path = JSON_PATH):
    """Сохраняет результаты парсинга в JSON."""

    output_path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=4
        ),
        encoding="utf-8"
    )


def main():
    """Самостоятельный запуск парсера."""

    if not HTML_PATH.exists():
        print(f"Файл не найден: {HTML_PATH}")
        return

    print("Загружаем HTML...")

    html = HTML_PATH.read_text(encoding="utf-8")

    # Артикул для самостоятельного запуска.
    product_id = "439785703"

    print("Разбираем карточки отзывов...")

    data = parse_reviews(html, product_id)

    save_reviews(data)

    print("\n" + "=" * 55)
    print("РЕЗУЛЬТАТЫ ПАРСИНГА")
    print("=" * 55)

    print(f"Товар: {data['name']}")
    print(f"Артикул: {data['product_id']}")
    print(f"Извлечено отзывов: {data['reviews_count']}")

    with_rating = sum(
        1 for review in data["reviews"]
        if review["rating"] is not None
    )

    with_text = sum(
        1 for review in data["reviews"]
        if review["text"]
        or review["pros"]
        or review["cons"]
    )

    print(f"Отзывов с оценкой: {with_rating}")
    print(f"Отзывов с текстом: {with_text}")

    print(f"\nJSON сохранён: {JSON_PATH}")

    print("\nПервые три отзыва:")

    for review in data["reviews"][:3]:
        print("\n" + "-" * 45)
        print(f"Автор: {review['author']}")
        print(f"Дата: {review['date']}")
        print(f"Оценка: {review['rating']}")
        print(f"Текст: {review['text']}")
        print(f"Достоинства: {review['pros']}")
        print(f"Недостатки: {review['cons']}")
        print(f"Категории: {review['categories']}")

    print("\n" + "=" * 55)
    print("ПРОВЕРКА ВСЕХ ТЕКСТОВЫХ ОТЗЫВОВ")
    print("=" * 55)

    for i, review in enumerate(data["reviews"], start=1):
        if any([
            review["text"],
            review["pros"],
            review["cons"],
            review["comment"]
        ]):
            print(f"\nОтзыв №{i}")
            print(f"Автор: {review['author']}")
            print(f"Оценка: {review['rating']}")
            print(f"Текст: {review['text']}")
            print(f"Достоинства: {review['pros']}")
            print(f"Недостатки: {review['cons']}")
            print(f"Комментарий: {review['comment']}")


if __name__ == "__main__":
    main()