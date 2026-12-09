from pathlib import Path
from playwright.sync_api import sync_playwright

PROJECT_ROOT = Path(__file__).resolve().parents[3]
HTML_PATH = PROJECT_ROOT / "wb_feedbacks.html"

# Параметры автоматической прокрутки
SCROLL_PAUSE = 2000
MAX_IDLE_SCROLLS = 5
MAX_SCROLLS = 100


def collect_reviews_from_page(page) -> tuple[str, str]:
    """
    Собирает отзывы из уже открытой страницы Wildberries.
    Не запускает и не закрывает браузер.

    Возвращает:
        ("success", html) — отзывы найдены;
        ("empty", html)   — отзывы отсутствуют;
        ("error", "")     — ошибка сбора.
    """

    try:
        cards = page.locator(
            '[data-testid="feedbacks-list-item"]'
        )

        print("\nОжидаем появления карточек отзывов...")

        try:
            cards.first.wait_for(
                state="attached",
                timeout=15000
            )

        except Exception:
            body_text = page.locator("body").inner_text()
            normalized_text = " ".join(body_text.lower().split())

            empty_phrases = [
                "пока нет отзывов",
                "отзывов пока нет",
                "нет отзывов"
            ]

            if any(
                phrase in normalized_text
                for phrase in empty_phrases
            ):
                print("У товара отсутствуют отзывы.")
                return "empty", page.content()

            print("Карточки отзывов не появились.")
            return "error", ""

        previous_count = cards.count()

        print(f"Первоначально найдено отзывов: {previous_count}")
        print("Начинаем автоматическую прокрутку...")

        idle_scrolls = 0
        scroll_number = 0

        while (
            idle_scrolls < MAX_IDLE_SCROLLS
            and scroll_number < MAX_SCROLLS
        ):
            scroll_number += 1

            page.evaluate(
                "window.scrollTo(0, document.body.scrollHeight)"
            )

            page.wait_for_timeout(SCROLL_PAUSE)

            current_count = cards.count()

            if current_count > previous_count:
                new_count = current_count - previous_count

                print(
                    f"Прокрутка {scroll_number}: "
                    f"+{new_count} отзывов "
                    f"(всего {current_count})"
                )

                previous_count = current_count
                idle_scrolls = 0

            else:
                idle_scrolls += 1

                print(
                    f"Прокрутка {scroll_number}: "
                    f"новых отзывов нет "
                    f"({idle_scrolls}/{MAX_IDLE_SCROLLS})"
                )

        final_count = cards.count()

        print("\nАвтоматическая прокрутка завершена.")
        print(f"Всего найдено карточек: {final_count}")

        if scroll_number >= MAX_SCROLLS:
            print(
                "Достигнут предельный лимит прокруток. "
                "Загрузка могла быть неполной."
            )

        # Возвращаем пользователя к началу страницы.
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(500)

        html = page.content()

        return "success", html

    except Exception as error:
        print(f"Ошибка сбора отзывов: {error}")
        return "error", ""

def fetch_reviews_page(product_id: str, headless: bool = False) -> str:
    """
    Загружает страницу отзывов Wildberries,
    автоматически прокручивает её и сохраняет HTML.
    Возвращает:
        "success" — отзывы найдены;
        "empty"   — отзывы отсутствуют;
        "error"   — ошибка получения страницы.
    """

    if not product_id.isdigit():
        print("Ошибка: артикул должен содержать только цифры.")
        return "error"

    url = (
        f"https://www.wildberries.ru/catalog/"
        f"{product_id}/feedbacks"
    )

    print("\nЗапускаем браузер...")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        page = browser.new_page(locale="ru-RU")

        try:
            print(f"Открываем страницу: {url}")

            response = page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=60000
            )

            if response:
                print(f"HTTP-статус: {response.status}")

            page.wait_for_timeout(10000)

            print(f"Заголовок страницы: {page.title()}")

            body_text = page.locator("body").inner_text()

            if "Проверяем браузер" in body_text:
                print(
                    "Обнаружена антибот-проверка. "
                    "Получение отзывов остановлено."
                )
                return "error"

            cards = page.locator(
                '[data-testid="feedbacks-list-item"]'
            )

            # Ожидаем появления первых отзывов
            try:
                cards.first.wait_for(
                    state="attached",
                    timeout=15000
                )

            except Exception:
                body_text = page.locator("body").inner_text()
                normalized_text = " ".join(body_text.lower().split())

                print("\nСодержимое страницы при отсутствии карточек:")
                print(normalized_text[:1500])

                empty_phrases = [
                    "пока нет отзывов",
                    "отзывов пока нет",
                    "нет отзывов"
                ]

                if any(
                    phrase in normalized_text
                    for phrase in empty_phrases
                ):
                    print("У товара отсутствуют отзывы.")

                    html = page.content()
                    HTML_PATH.write_text(
                        html,
                        encoding="utf-8"
                    )

                    print(f"HTML успешно сохранён: {HTML_PATH}")

                    return "empty"

                print("Карточки отзывов не появились.")
                return "error"

            previous_count = cards.count()

            print(
                f"\nПервоначально найдено отзывов: "
                f"{previous_count}"
            )
            print("\nНачинаем автоматическую прокрутку...")

            idle_scrolls = 0
            scroll_number = 0

            while (
                idle_scrolls < MAX_IDLE_SCROLLS
                and scroll_number < MAX_SCROLLS
            ):
                scroll_number += 1

                page.evaluate(
                    "window.scrollTo(0, document.body.scrollHeight)"
                )

                page.wait_for_timeout(SCROLL_PAUSE)

                current_count = cards.count()

                if current_count > previous_count:
                    new_count = current_count - previous_count

                    print(
                        f"Прокрутка {scroll_number}: "
                        f"+{new_count} отзывов "
                        f"(всего {current_count})"
                    )

                    previous_count = current_count
                    idle_scrolls = 0

                else:
                    idle_scrolls += 1

                    print(
                        f"Прокрутка {scroll_number}: "
                        f"новых отзывов нет "
                        f"({idle_scrolls}/{MAX_IDLE_SCROLLS})"
                    )

            final_count = cards.count()

            print("\nАвтоматическая прокрутка завершена.")
            print(f"Всего найдено карточек: {final_count}")

            if scroll_number >= MAX_SCROLLS:
                print(
                    "Достигнут предельный лимит прокруток. "
                    "Загрузка могла быть неполной."
                )

            html = page.content()

            HTML_PATH.write_text(
                html,
                encoding="utf-8"
            )

            print(f"HTML успешно сохранён: {HTML_PATH}")

            return "success"

        except Exception as error:
            print(f"Ошибка получения страницы: {error}")
            return "error"

        finally:
            browser.close()


def show_product_report(product_id: str, report: dict):
    """
    Повторно открывает страницу отзывов Wildberries,
    отображает сводный отчёт над списком отзывов
    и ждёт закрытия браузера пользователем.
    """

    if not product_id.isdigit():
        print("Ошибка: некорректный артикул товара.")
        return

    url = (
        f"https://www.wildberries.ru/catalog/"
        f"{product_id}/feedbacks"
    )

    print("\nОткрываем страницу с результатами анализа...")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page(locale="ru-RU")

        try:
            page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=60000
            )

            page.wait_for_timeout(7000)

            body_text = page.locator("body").inner_text()

            if (
                "Проверяем браузер" in body_text
                or "подозрительная активность" in body_text.lower()
            ):
                print(
                    "Wildberries ограничил доступ к странице. "
                    "Отчёт не удалось отобразить."
                )
                return

            # Внедряем блок отчёта над отзывами.
            page.evaluate(
                """
                (report) => {
                    const oldPanel = document.getElementById(
                        "rubert-analysis-panel"
                    );

                    if (oldPanel) oldPanel.remove();

                    const panel = document.createElement("div");
                    panel.id = "rubert-analysis-panel";

                    panel.style.cssText = `
                        margin: 20px auto;
                        padding: 24px;
                        max-width: 1100px;
                        background: #ffffff;
                        border: 1px solid #e5e5e5;
                        border-radius: 12px;
                        color: #242424;
                        font-family: Arial, sans-serif;
                        box-shadow: 0 2px 8px rgba(0,0,0,0.08);
                    `;

                    const total = report.total_reviews || 0;
                    const classified =
                        report.classified_reviews_count || 0;

                    const counts = report.sentiment_counts || {};
                    const percentages =
                        report.sentiment_percentages || {};

                    panel.innerHTML = `
                        <h2 style="margin: 0 0 8px;">
                            Анализ отзывов с помощью RuBERT
                        </h2>

                        <p style="color: #777; margin-bottom: 20px;">
                            Артикул товара: ${report.product_id}
                        </p>

                        <div style="
                            display: flex;
                            flex-wrap: wrap;
                            gap: 16px;
                            margin-bottom: 24px;
                        ">
                            <div style="
                                flex: 1;
                                min-width: 150px;
                                padding: 16px;
                                background: #f5f5f5;
                                border-radius: 8px;
                            ">
                                <div style="font-size: 28px;
                                            font-weight: bold;">
                                    ${total}
                                </div>
                                <div>Всего отзывов</div>
                            </div>

                            <div style="
                                flex: 1;
                                min-width: 150px;
                                padding: 16px;
                                background: #f5f5f5;
                                border-radius: 8px;
                            ">
                                <div style="font-size: 28px;
                                            font-weight: bold;">
                                    ${classified}
                                </div>
                                <div>Проанализировано</div>
                            </div>
                        </div>

                        <h3>Распределение тональности</h3>

                        <div style="margin: 12px 0;">
                            <div style="display:flex;
                                        justify-content:space-between;">
                                <span>Положительные</span>
                                <b>${counts.positive || 0}
                                   (${percentages.positive || 0}%)</b>
                            </div>
                            <div style="height:10px;
                                        background:#eeeeee;
                                        border-radius:8px;">
                                <div style="
                                    height:10px;
                                    width:${percentages.positive || 0}%;
                                    background:#16a34a;
                                    border-radius:8px;">
                                </div>
                            </div>
                        </div>

                        <div style="margin: 12px 0;">
                            <div style="display:flex;
                                        justify-content:space-between;">
                                <span>Нейтральные</span>
                                <b>${counts.neutral || 0}
                                   (${percentages.neutral || 0}%)</b>
                            </div>
                            <div style="height:10px;
                                        background:#eeeeee;
                                        border-radius:8px;">
                                <div style="
                                    height:10px;
                                    width:${percentages.neutral || 0}%;
                                    background:#d69e36;
                                    border-radius:8px;">
                                </div>
                            </div>
                        </div>

                        <div style="margin: 12px 0;">
                            <div style="display:flex;
                                        justify-content:space-between;">
                                <span>Отрицательные</span>
                                <b>${counts.negative || 0}
                                   (${percentages.negative || 0}%)</b>
                            </div>
                            <div style="height:10px;
                                        background:#eeeeee;
                                        border-radius:8px;">
                                <div style="
                                    height:10px;
                                    width:${percentages.negative || 0}%;
                                    background:#dc2626;
                                    border-radius:8px;">
                                </div>
                            </div>
                        </div>

                        <p style="
                            margin-top: 20px;
                            color: #777;
                            font-size: 12px;
                        ">
                            Проценты рассчитаны относительно количества
                            классифицированных отзывов.
                        </p>
                    `;

                    const reviews = document.querySelector(
                        '[data-testid="feedbacks-list-item"]'
                    );

                    const container = reviews
                        ? reviews.parentElement
                        : null;

                    if (container) {
                        container.parentElement.insertBefore(
                            panel,
                            container
                        );
                    } else {
                        document.body.prepend(panel);
                    }
                }
                """,
                report
            )

            print("Сводный отчёт отображён на странице Wildberries.")
            print("Закройте окно браузера, чтобы продолжить.")

            # Ожидаем закрытия браузера пользователем без ограничения времени.
            page.wait_for_event("close", timeout=0)

            print("Окно браузера закрыто.")

        except Exception as error:
            print(f"Ошибка отображения отчёта: {error}")

        finally:
            browser.close()

def main():
    product_id = input("Введите артикул товара: ").strip()

    result = fetch_reviews_page(product_id)

    if result == "success":
        print("\nПолучение страницы завершено успешно.")
    elif result == "empty":
        print("\nУ товара нет отзывов.")
    else:
        print("\nНе удалось получить страницу отзывов.")


if __name__ == "__main__":
    main()