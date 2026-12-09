import requests
from bs4 import BeautifulSoup

url = "https://www.wildberries.ru/catalog/439785703/detail.aspx"

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8",
}

try:
    response = requests.get(
        url,
        headers=headers,
        timeout=30,
        allow_redirects=True
    )

    print("HTTP status:", response.status_code)
    print("Final URL:", response.url)
    print("Content-Type:", response.headers.get("Content-Type"))
    print("Page size:", len(response.content), "bytes")

    response.encoding = response.apparent_encoding

    soup = BeautifulSoup(response.text, "html.parser")

    print("Page title:", soup.title)

    print("\nFirst 1000 characters:")
    print(response.text[:1000])

except requests.RequestException as e:
    print("Request error:", e)