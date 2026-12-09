from app.ml.classifier import predict, predict_batch

test_reviews = [
    {
        "text": "Отличный товар, полностью соответствует описанию. Покупкой доволен!",
        "pros": "Хорошее качество, быстрая доставка",
        "cons": "",
    },
    {
        "text": "Товар совершенно не понравился. Перестал работать через два дня.",
        "pros": "",
        "cons": "Низкое качество, неисправность",
    },
    {
        "text": "Обычный товар, ничего особенного. Свою функцию выполняет.",
        "pros": "",
        "cons": "",
    },
    {
        "text": "",
        "pros": "Качественная сборка, удобное использование",
        "cons": "Немного высокая цена",
    },
]

print("\n" + "=" * 65)
print("ОДИНОЧНАЯ КЛАССИФИКАЦИЯ")
print("=" * 65)

for index, review in enumerate(test_reviews, start=1):
    result = predict(**review)

    print(f"\nОтзыв №{index}")
    print(f"Класс: {result['label_ru']}")
    print(f"Уверенность: {result['confidence']:.2%}")

print("\n" + "=" * 65)
print("ПАКЕТНАЯ КЛАССИФИКАЦИЯ")
print("=" * 65)

batch_results = predict_batch(test_reviews)

for index, result in enumerate(batch_results, start=1):
    print(f"\nОтзыв №{index}")
    print(f"Текст: {result['combined_text']}")
    print(f"Класс: {result['label_ru']}")
    print(f"Уверенность: {result['confidence']:.2%}")

    print("Вероятности:")
    for label, probability in result["probabilities"].items():
        print(f"  {label}: {probability:.2%}")

print("\n" + "=" * 65)
print(f"Обработано отзывов: {len(batch_results)}")
print("Пакетная классификация завершена успешно.")
print("=" * 65)