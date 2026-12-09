from playwright.sync_api import sync_playwright

url = "https://www.wildberries.ru/catalog/439785703/feedbacks"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page(locale="ru-RU")

    try:
        response = page.goto(url, wait_until="domcontentloaded", timeout=60000)

        print("HTTP status:", response.status if response else None)
        print("Final URL:", page.url)

        page.wait_for_timeout(30000)

        print("\nТекст страницы:")
        print(page.locator("body").inner_text()[:12000])

        # Сохраняем HTML до закрытия браузера
        html = page.content()

        with open("wb_feedbacks.html", "w", encoding="utf-8") as f:
            f.write(html)

        print("\nHTML успешно сохранён в wb_feedbacks.html")

        page.screenshot(
            path="wb_feedbacks.png",
            full_page=True
        )

        input("\nНажми Enter для закрытия браузера...")
    except Exception as e:
        print("Ошибка:", e)
    finally:
        browser.close()