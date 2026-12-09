import re
import queue

from app.parsers.wb.parse_wb_reviews import parse_reviews
from app.parsers.wb.process_wb_product import (
    classify_reviews,
    create_product_report
)
from playwright.sync_api import sync_playwright
from app.parsers.wb.fetch_wb_reviews import collect_reviews_from_page

WB_HOME_URL = "https://www.wildberries.ru/"

def inject_analysis_button(page):
    result = page.evaluate("""
        () => {
            if (document.getElementById("wb-sentiment-panel")) {
                return true;
            }

            const firstReview = document.querySelector(
                '[data-testid="feedbacks-list-item"]'
            );

            if (!firstReview || !firstReview.parentElement) {
                return false;
            }

            const panel = document.createElement("div");
            panel.id = "wb-sentiment-panel";

            panel.style.cssText = `
                width: 100%;
                box-sizing: border-box;
                margin: 20px 0;
                padding: 20px;
                background: white;
                border: 1px solid #e5e5e5;
                border-radius: 12px;
            `;

            panel.innerHTML = `
                <div style="
                    font-size: 19px;
                    font-weight: 700;
                    margin-bottom: 14px;
                ">
                    Анализ тональности отзывов
                </div>

                <button id="wb-sentiment-button" style="
                    padding: 12px 22px;
                    background: #cb11ab;
                    color: white;
                    border: none;
                    border-radius: 8px;
                    font-size: 15px;
                    font-weight: 600;
                    cursor: pointer;
                ">
                    Начать анализ
                </button>

                <div id="wb-sentiment-content"></div>
            `;

            firstReview.parentElement.insertBefore(
                panel,
                firstReview
            );

            const button = panel.querySelector(
                "#wb-sentiment-button"
            );

            const content = panel.querySelector(
                "#wb-sentiment-content"
            );

            button.addEventListener("click", () => {
                button.disabled = true;
                button.style.opacity = "0.6";
                button.textContent = "Выполняется анализ...";

                content.innerHTML = `
                    <div style="
                        display: flex;
                        align-items: center;
                        gap: 12px;
                        margin-top: 18px;
                        color: #777;
                        font-size: 14px;
                    ">
                        <div style="
                            width: 20px;
                            height: 20px;
                            border: 3px solid #eee;
                            border-top-color: #cb11ab;
                            border-radius: 50%;
                            animation: wb-sentiment-spin 0.8s linear infinite;
                        "></div>

                        Анализируем отзывы. Пожалуйста, подождите...
                    </div>
                `;

                if (window.requestReviewAnalysis) {
                    window.requestReviewAnalysis();
                }
            });

            if (!document.getElementById("wb-sentiment-style")) {
                const style = document.createElement("style");
                style.id = "wb-sentiment-style";
                style.textContent = `
                    @keyframes wb-sentiment-spin {
                        to { transform: rotate(360deg); }
                    }
                `;
                document.head.appendChild(style);
            }

            return true;
        }
    """)

    return result


def display_product_report(page, report):
    page.evaluate(
        """
        (report) => {
            const content = document.getElementById(
                "wb-sentiment-content"
            );

            const button = document.getElementById(
                "wb-sentiment-button"
            );

            if (!content || !button) return;

            const counts = report.sentiment_counts || {};
            const percentages = report.sentiment_percentages || {};

            const total = report.total_reviews || 0;
            const classified = report.classified_reviews_count || 0;

            const panel = document.createElement("div");

            panel.style.cssText = `
                margin-top: 20px;
                padding: 20px;
                background: #fafafa;
                border: 1px solid #e5e5e5;
                border-radius: 10px;
                color: #242424;
                font-family: Arial, sans-serif;
            `;

            panel.innerHTML = `
                <h3 style="margin: 0 0 20px; font-size: 20px;">
                    Результаты анализа
                </h3>

                <div style="
                    display: flex;
                    flex-wrap: wrap;
                    gap: 12px;
                    margin-bottom: 24px;
                ">
                    <div style="
                        flex: 1;
                        min-width: 150px;
                        padding: 16px;
                        background: white;
                        border: 1px solid #e5e5e5;
                        border-radius: 8px;
                    ">
                        <div style="font-size: 28px; font-weight: 700;">
                            ${total}
                        </div>
                        <div style="color: #777; font-size: 14px;">
                            Всего отзывов
                        </div>
                    </div>

                    <div style="
                        flex: 1;
                        min-width: 150px;
                        padding: 16px;
                        background: white;
                        border: 1px solid #e5e5e5;
                        border-radius: 8px;
                    ">
                        <div style="font-size: 28px; font-weight: 700;">
                            ${classified}
                        </div>
                        <div style="color: #777; font-size: 14px;">
                            Проанализировано
                        </div>
                    </div>
                </div>

                <h4 style="margin: 0 0 18px; font-size: 16px;">
                    Распределение тональности
                </h4>

                <div id="wb-sentiment-bars"></div>

                <div style="
                    margin-top: 20px;
                    height: 12px;
                    display: flex;
                    overflow: hidden;
                    border-radius: 8px;
                    background: #eeeeee;
                ">
                    <div style="
                        width: ${percentages.positive || 0}%;
                        background: #16a34a;
                    "></div>

                    <div style="
                        width: ${percentages.neutral || 0}%;
                        background: #d69e36;
                    "></div>

                    <div style="
                        width: ${percentages.negative || 0}%;
                        background: #dc2626;
                    "></div>
                </div>

                <p style="
                    margin: 16px 0 0;
                    color: #888;
                    font-size: 12px;
                ">
                    Проценты рассчитаны относительно количества
                    классифицированных отзывов.
                </p>
            `;

            const bars = panel.querySelector("#wb-sentiment-bars");

            const items = [
                {
                    key: "positive",
                    label: "Положительные",
                    color: "#16a34a"
                },
                {
                    key: "neutral",
                    label: "Нейтральные",
                    color: "#d69e36"
                },
                {
                    key: "negative",
                    label: "Отрицательные",
                    color: "#dc2626"
                }
            ];

            items.forEach(item => {
                const count = counts[item.key] || 0;
                const percentage = percentages[item.key] || 0;

                const row = document.createElement("div");
                row.style.cssText = "margin-bottom: 18px;";

                row.innerHTML = `
                    <div style="
                        display: flex;
                        justify-content: space-between;
                        align-items: center;
                        gap: 12px;
                        margin-bottom: 7px;
                        font-size: 14px;
                    ">
                        <span>${item.label}</span>
                        <strong>
                            ${count} (${Number(percentage).toFixed(2)}%)
                        </strong>
                    </div>

                    <div style="
                        height: 10px;
                        background: #eeeeee;
                        border-radius: 8px;
                        overflow: hidden;
                    ">
                        <div style="
                            height: 100%;
                            width: ${Math.max(0, Math.min(100, percentage))}%;
                            background: ${item.color};
                            border-radius: 8px;
                        "></div>
                    </div>
                `;

                bars.appendChild(row);
            });

            content.replaceChildren(panel);

            button.textContent = "Перезапустить анализ";
            button.disabled = false;
            button.style.opacity = "1";
            button.style.cursor = "pointer";
        }
        """,
        report
    )


def display_review_sentiments(page, classified_data):
    if page.is_closed():
        return

    page.evaluate(
        """
        (classifiedData) => {
            const reviews = classifiedData.classified_reviews || [];

            const sentimentMap = new Map();

            reviews.forEach(review => {
                sentimentMap.set(
                    review.review_index,
                    review.sentiment
                );
            });

            const styles = {
                positive: {
                    label: "Положительный",
                    color: "#16a34a",
                    background: "#dcfce7"
                },
                neutral: {
                    label: "Нейтральный",
                    color: "#b7791f",
                    background: "#fef3c7"
                },
                negative: {
                    label: "Отрицательный",
                    color: "#dc2626",
                    background: "#fee2e2"
                },
                unknown: {
                    label: "Не распознан",
                    color: "#777777",
                    background: "#eeeeee"
                }
            };

            const cards = document.querySelectorAll(
                '[data-testid="feedbacks-list-item"]'
            );

            cards.forEach((card, index) => {
                const sentiment = sentimentMap.get(index);
                const style = styles[sentiment] || styles.unknown;

                const ratingBlocks = card.querySelectorAll(
                    ".ratingWrap--jFeKZ"
                );

                ratingBlocks.forEach(ratingBlock => {
                    const oldBadge = ratingBlock.querySelector(
                        ".wb-review-sentiment"
                    );

                    if (oldBadge) {
                        oldBadge.remove();
                    }

                    const badge = document.createElement("span");
                    badge.className = "wb-review-sentiment";
                    badge.textContent = style.label;
                    badge.title = "Результат классификации модели RuBERT";

                    badge.style.cssText = `
                        display: inline-flex;
                        align-items: center;
                        justify-content: center;

                        padding: 3px 7px;
                        margin-right: 8px;

                        border-radius: 5px;
                        background: ${style.background};
                        color: ${style.color};

                        font-family: Arial, sans-serif;
                        font-size: 11px;
                        font-weight: 600;
                        line-height: 1.4;
                        white-space: nowrap;
                        vertical-align: middle;
                    `;

                    ratingBlock.style.display = "flex";
                    ratingBlock.style.alignItems = "center";
                    ratingBlock.style.gap = "8px";

                    ratingBlock.insertBefore(
                        badge,
                        ratingBlock.firstChild
                    );
                });
            });
        }
        """,
        classified_data
    )


def set_scroll_notice(page, visible):
    if page.is_closed():
        return

    page.evaluate(
        """
        (visible) => {
            const noticeId = "wb-scroll-notice";
            let notice = document.getElementById(noticeId);

            if (visible) {
                if (!notice) {
                    notice = document.createElement("div");
                    notice.id = noticeId;

                    notice.textContent =
                        "Идёт считывание отзывов через прокрутку страницы. " +
                        "Пожалуйста, ничего не трогайте...";

                    notice.style.cssText = `
                        position: fixed;
                        top: 0;
                        left: 50%;
                        transform: translate(-50%, -20px);
                        opacity: 0;
                        z-index: 2147483647;

                        padding: 13px 30px;
                        width: max-content;
                        max-width: calc(100vw - 24px);
                        box-sizing: border-box;
                        white-space: nowrap;

                        background: #cb11ab;
                        color: white;
                        border-radius: 10px;

                        font-family: Arial, sans-serif;
                        font-size: 14px;
                        font-weight: 600;
                        text-align: center;
                        line-height: 1.4;

                        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2);

                        transition:
                            opacity 0.35s ease,
                            transform 0.35s ease,
                            top 0.25s ease;
                    `;

                    document.body.appendChild(notice);
                }

                let headerBottom = 0;

                document.querySelectorAll("body *").forEach(element => {
                    if (element === notice || notice.contains(element)) {
                        return;
                    }

                    const style = getComputedStyle(element);
                    const rect = element.getBoundingClientRect();

                    const isPinned =
                        style.position === "fixed" ||
                        style.position === "sticky";

                    if (
                        isPinned &&
                        rect.top <= 5 &&
                        rect.bottom > 0 &&
                        rect.height >= 30 &&
                        rect.height <= 250 &&
                        rect.width > window.innerWidth * 0.5
                    ) {
                        headerBottom = Math.max(
                            headerBottom,
                            rect.bottom
                        );
                    }
                });

                notice.style.top = `${headerBottom + 12}px`;

                requestAnimationFrame(() => {
                    notice.style.opacity = "1";
                    notice.style.transform = "translate(-50%, 0)";
                });

            } else if (notice) {
                notice.style.opacity = "0";
                notice.style.transform = "translate(-50%, -20px)";

                setTimeout(() => {
                    const currentNotice =
                        document.getElementById(noticeId);

                    if (
                        currentNotice &&
                        currentNotice.style.opacity === "0"
                    ) {
                        currentNotice.remove();
                    }
                }, 400);
            }
        }
        """,
        visible
    )


def restore_cached_report(page, product_id, analysis_cache):
    cached_result = analysis_cache.get(product_id)

    if cached_result is None:
        return False

    print(
        f"Найдены сохранённые результаты товара {product_id}. "
        "Восстанавливаем отчёт..."
    )

    display_product_report(
        page,
        cached_result["report"]
    )

    display_review_sentiments(
        page,
        cached_result["data"]
    )

    return True


def main():
    print("=" * 55)
    print("АНАЛИЗ ОТЗЫВОВ WILDBERRIES С ПОМОЩЬЮ RUBERT")
    print("=" * 55)

    analysis_queue = queue.Queue()
    last_url = None
    analysis_cache = {}

    print("\nЗапускаем браузер...")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)

        context = browser.new_context(
            locale="ru-RU"
        )

        page = context.new_page()

        page.expose_function(
            "requestReviewAnalysis",
            lambda: analysis_queue.put(True)
        )

        try:
            print(f"\nОткрываем Wildberries: {WB_HOME_URL}")

            page.goto(
                WB_HOME_URL,
                wait_until="domcontentloaded",
                timeout=60000
            )

            print("\nWildberries открыт.")
            print("Перейдите самостоятельно на страницу отзывов.")
            print("Для завершения работы закройте окно браузера.")

            while not page.is_closed():
                current_url = page.url

                if current_url != last_url:

                    if last_url is not None:
                        page.evaluate("""
                            const panel = document.getElementById(
                                "wb-sentiment-panel"
                            );

                            if (panel) {
                                panel.remove();
                            }
                        """)

                    last_url = current_url

                    print(f"\nОбнаружено изменение страницы: {current_url}")

                if "/feedbacks" not in current_url:
                    page.wait_for_timeout(500)
                    continue

                print(f"\nОбнаружена страница отзывов: {page.url}")

                if inject_analysis_button(page):
                    print("Панель анализа добавлена.")

                    match = re.search(
                        r"/catalog/(\d+)",
                        current_url
                    )

                    if match:
                        product_id = match.group(1)

                        if restore_cached_report(
                            page,
                            product_id,
                            analysis_cache
                        ):
                            print("Используем данные из кэша.")
                        else:
                            print("Сохранённый анализ не найден.")

                else:
                    print("Не удалось добавить панель анализа.")

                    page.wait_for_timeout(1000)
                    continue

                while not page.is_closed():

                    if page.url != current_url:
                        break

                    panel_exists = page.locator(
                        "#wb-sentiment-panel"
                    ).count() > 0

                    if not panel_exists:
                        if inject_analysis_button(page):
                            print("Панель анализа восстановлена.")

                            match = re.search(
                                r"/catalog/(\d+)",
                                page.url
                            )

                            if match:
                                product_id = match.group(1)

                                restore_cached_report(
                                    page,
                                    product_id,
                                    analysis_cache
                                )

                    try:
                        analysis_queue.get_nowait()
                    except queue.Empty:
                        page.wait_for_timeout(200)
                        continue

                    match = re.search(
                        r"/catalog/(\d+)",
                        page.url
                    )

                    if not match:
                        print("Не удалось определить артикул товара.")
                        continue

                    product_id = match.group(1)

                    print("\n" + "=" * 55)
                    print(f"НАЧАЛО АНАЛИЗА ТОВАРА {product_id}")
                    print("=" * 55)

                    try:
                        set_scroll_notice(page, True)

                        try:
                            status, html = collect_reviews_from_page(page)
                        finally:
                            if not page.is_closed():
                                set_scroll_notice(page, False)
                                page.wait_for_timeout(400)

                        if status == "error":
                            raise RuntimeError(
                                "Не удалось собрать отзывы."
                            )

                        print("\nРазбираем HTML...")

                        data = parse_reviews(
                            html,
                            product_id
                        )

                        print(
                            f"Найдено отзывов: "
                            f"{data['reviews_count']}"
                        )

                        print("\nВыполняем классификацию...")

                        classified_data = classify_reviews(data)

                        report = create_product_report(classified_data)

                        print("\nАнализ завершён.")

                        analysis_cache[product_id] = {
                            "report": report,
                            "data": classified_data
                        }

                        print(
                            f"Результаты товара {product_id} "
                            "сохранены в кэше."
                        )

                        display_product_report(page, report)
                        display_review_sentiments(page, classified_data)

                        print(
                            "Отчёт и метки тональности отображены "
                            "на странице Wildberries."
                        )

                    except Exception as error:
                        print(f"\nОшибка анализа: {error}")

                        if not page.is_closed():
                            page.evaluate(
                                """
                                (message) => {
                                    const content = document.getElementById(
                                        "wb-sentiment-content"
                                    );

                                    const button = document.getElementById(
                                        "wb-sentiment-button"
                                    );

                                    if (content) {
                                        content.textContent =
                                            "Ошибка анализа: " + message;
                                    }

                                    if (button) {
                                        button.disabled = false;
                                        button.style.opacity = "1";
                                        button.textContent = "Повторить анализ";
                                    }
                                }
                                """,
                                str(error)
                            )

        except Exception as error:
            print(f"\nОшибка работы браузера: {error}")

        finally:
            if browser.is_connected():
                browser.close()

            print("\nРабота программы завершена.")


if __name__ == "__main__":
    main()