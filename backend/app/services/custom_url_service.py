
from __future__ import annotations

import ipaddress
import re
import socket
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx


MAX_URLS = 10
MAX_REDIRECTS = 5
MAX_RESPONSE_BYTES = 5 * 1024 * 1024
REQUEST_TIMEOUT = httpx.Timeout(
    connect=5.0,
    read=15.0,
    write=5.0,
    pool=5.0,
)

USER_AGENT = (
    "DeepResearchAI/1.0 "
    "(research content retrieval; contact: administrator)"
)

BLOCKED_HOST_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".test",
    ".invalid",
    ".example",
)


class CustomURLFetchError(Exception):
    """Raised when a custom URL cannot be fetched safely."""


def _normalize_url(url: str) -> str:
    if not isinstance(url, str):
        raise CustomURLFetchError("URL must be a string.")

    url = url.strip()

    if not url or len(url) > 2048:
        raise CustomURLFetchError("URL is empty or exceeds 2048 characters.")

    try:
        parsed = urlsplit(url)
    except ValueError as exc:
        raise CustomURLFetchError("Invalid URL.") from exc

    if parsed.scheme.lower() not in {"http", "https"}:
        raise CustomURLFetchError("Only HTTP and HTTPS URLs are allowed.")

    if not parsed.hostname:
        raise CustomURLFetchError("URL hostname is missing.")

    if parsed.username is not None or parsed.password is not None:
        raise CustomURLFetchError("URLs containing credentials are not allowed.")

    try:
        port = parsed.port
    except ValueError as exc:
        raise CustomURLFetchError("Invalid URL port.") from exc

    if port is not None and port not in {80, 443}:
        raise CustomURLFetchError("Only ports 80 and 443 are allowed.")

    hostname = parsed.hostname.lower().rstrip(".")

    if not hostname:
        raise CustomURLFetchError("Invalid hostname.")

    if hostname == "localhost" or hostname.endswith(BLOCKED_HOST_SUFFIXES):
        raise CustomURLFetchError("Local and internal hostnames are blocked.")

    normalized_netloc = hostname

    if ":" in hostname:
        normalized_netloc = f"[{hostname}]"

    if port is not None:
        normalized_netloc = f"{normalized_netloc}:{port}"

    return urlunsplit(
        (
            parsed.scheme.lower(),
            normalized_netloc,
            parsed.path or "/",
            parsed.query,
            "",
        )
    )


def _validate_public_host(url: str) -> None:
    normalized = _normalize_url(url)
    hostname = urlsplit(normalized).hostname

    if not hostname:
        raise CustomURLFetchError("Hostname is missing.")

    try:
        direct_ip = ipaddress.ip_address(hostname)
    except ValueError:
        direct_ip = None

    if direct_ip is not None:
        if not direct_ip.is_global:
            raise CustomURLFetchError(
                "Private, reserved and non-public IP addresses are blocked."
            )
        return

    try:
        addresses = socket.getaddrinfo(
            hostname,
            None,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as exc:
        raise CustomURLFetchError(
            "Could not resolve the URL hostname."
        ) from exc

    if not addresses:
        raise CustomURLFetchError("Hostname resolved to no addresses.")

    for address in addresses:
        resolved_ip = address[4][0]

        try:
            parsed_ip = ipaddress.ip_address(resolved_ip)
        except ValueError as exc:
            raise CustomURLFetchError(
                "Hostname returned an invalid IP address."
            ) from exc

        if not parsed_ip.is_global:
            raise CustomURLFetchError(
                "Hostname resolves to a private or non-public IP address."
            )


class _ArticleHTMLParser(HTMLParser):
    BLOCK_TAGS = {
        "article",
        "main",
        "section",
        "p",
        "div",
        "br",
        "li",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "blockquote",
        "pre",
        "tr",
    }

    SKIP_TAGS = {
        "script",
        "style",
        "noscript",
        "svg",
        "nav",
        "footer",
        "header",
        "aside",
        "form",
        "iframe",
        "button",
        "input",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)

        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.article_parts: list[str] = []

        self.metadata: dict[str, str] = {}
        self.canonical_url: str | None = None

        self._skip_depth = 0
        self._in_title = False
        self._article_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        attributes = dict(attrs)

        if tag == "title":
            self._in_title = True

        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
            return

        if self._skip_depth:
            return

        if tag == "link":
            rel = attributes.get("rel", "").lower()

            if "canonical" in rel:
                self.canonical_url = attributes.get("href")

        if tag == "meta":
            key = (
                attributes.get("name")
                or attributes.get("property")
                or ""
            ).strip().lower()

            value = attributes.get("content", "").strip()

            if key and value:
                self.metadata.setdefault(key, value)

        if tag in {"article", "main"}:
            self._article_depth += 1

        if tag in self.BLOCK_TAGS:
            self.text_parts.append("\n")

            if self._article_depth:
                self.article_parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

        if tag in self.SKIP_TAGS:
            if self._skip_depth:
                self._skip_depth -= 1
            return

        if self._skip_depth:
            return

        if tag in {"article", "main"} and self._article_depth:
            self._article_depth -= 1

        if tag in self.BLOCK_TAGS:
            self.text_parts.append("\n")

            if self._article_depth:
                self.article_parts.append("\n")

    def handle_data(self, data: str) -> None:
        value = data.strip()

        if not value:
            return

        if self._in_title:
            self.title_parts.append(value)

        if self._skip_depth:
            return

        self.text_parts.append(value)

        if self._article_depth:
            self.article_parts.append(value)


def _clean_text(value: str) -> str:
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n\s*\n+", "\n\n", value)
    return value.strip()


def _extract_html(html: str) -> dict:
    parser = _ArticleHTMLParser()

    try:
        parser.feed(html)
        parser.close()
    except Exception as exc:
        raise CustomURLFetchError(
            "Could not parse webpage HTML."
        ) from exc

    title = _clean_text(" ".join(parser.title_parts))

    article_text = _clean_text(" ".join(parser.article_parts))
    body_text = _clean_text(" ".join(parser.text_parts))

    content = article_text if len(article_text) >= 300 else body_text

    if len(content) < 100:
        raise CustomURLFetchError(
            "The webpage does not contain enough readable text."
        )

    metadata = parser.metadata

    description = (
        metadata.get("description")
        or metadata.get("og:description")
        or ""
    )

    author = (
        metadata.get("author")
        or metadata.get("article:author")
        or ""
    )

    published_at = (
        metadata.get("article:published_time")
        or metadata.get("datepublished")
        or metadata.get("date")
        or ""
    )

    if not title:
        title = metadata.get("og:title") or "Untitled webpage"

    return {
        "title": title[:500],
        "summary": description[:2000],
        "author": author[:300],
        "published_at": published_at[:100] or None,
        "canonical_url": parser.canonical_url,
        "extracted_content": content[:MAX_RESPONSE_BYTES],
    }


def _fetch_single_url(url: str) -> dict:
    current_url = _normalize_url(url)

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Encoding": "identity",
    }

    with httpx.Client(
        timeout=REQUEST_TIMEOUT,
        follow_redirects=False,
        trust_env=False,
        headers=headers,
    ) as client:

        for redirect_number in range(MAX_REDIRECTS + 1):
            _validate_public_host(current_url)

            try:
                with client.stream("GET", current_url) as response:
                    if response.status_code in {
                        301,
                        302,
                        303,
                        307,
                        308,
                    }:
                        if redirect_number >= MAX_REDIRECTS:
                            raise CustomURLFetchError(
                                "Maximum redirect limit exceeded."
                            )

                        location = response.headers.get("location")

                        if not location:
                            raise CustomURLFetchError(
                                "Redirect response has no destination."
                            )

                        current_url = _normalize_url(
                            urljoin(current_url, location)
                        )
                        continue

                    response.raise_for_status()

                    content_type = (
                        response.headers.get("content-type", "")
                        .split(";", 1)[0]
                        .strip()
                        .lower()
                    )

                    if content_type not in {
                        "text/html",
                        "application/xhtml+xml",
                    }:
                        raise CustomURLFetchError(
                            "URL did not return an HTML webpage."
                        )

                    content_length = response.headers.get(
                        "content-length"
                    )

                    if content_length:
                        try:
                            if int(content_length) > MAX_RESPONSE_BYTES:
                                raise CustomURLFetchError(
                                    "Webpage exceeds the 5 MB limit."
                                )
                        except ValueError:
                            pass

                    chunks: list[bytes] = []
                    total_bytes = 0

                    for chunk in response.iter_bytes():
                        total_bytes += len(chunk)

                        if total_bytes > MAX_RESPONSE_BYTES:
                            raise CustomURLFetchError(
                                "Webpage exceeds the 5 MB limit."
                            )

                        chunks.append(chunk)

                    raw_content = b"".join(chunks)

                    encoding = response.encoding or "utf-8"

                    try:
                        html = raw_content.decode(
                            encoding,
                            errors="replace",
                        )
                    except LookupError:
                        html = raw_content.decode(
                            "utf-8",
                            errors="replace",
                        )

                    extracted = _extract_html(html)

                    canonical = extracted.pop("canonical_url")

                    if canonical:
                        try:
                            canonical = urljoin(current_url, canonical)
                            canonical = _normalize_url(canonical)
                        except CustomURLFetchError:
                            canonical = current_url
                    else:
                        canonical = current_url

                    parsed = urlsplit(current_url)

                    return {
                        **extracted,
                        "url": current_url,
                        "canonical_url": canonical,
                        "publisher": parsed.hostname or "",
                        "retrieved_at": datetime.now(
                            timezone.utc
                        ).isoformat(),
                        "category": "custom_url",
                        "content_length": len(
                            extracted["extracted_content"]
                        ),
                        "extraction_status": "success",
                        "extraction_depth": "custom_url",
                        "extraction_error": None,
                        "score": 1.0,
                        "query": "User-provided URL",
                    }

            except httpx.HTTPError as exc:
                raise CustomURLFetchError(
                    f"Could not retrieve webpage: {type(exc).__name__}."
                ) from exc

    raise CustomURLFetchError("Unable to retrieve webpage.")


def fetch_custom_urls(
    custom_urls: list[str] | None,
) -> tuple[list[dict], list[str]]:
    if not custom_urls:
        return [], []

    if len(custom_urls) > MAX_URLS:
        return [], [
            f"Maximum {MAX_URLS} custom URLs are allowed."
        ]

    sources: list[dict] = []
    errors: list[str] = []
    seen_urls: set[str] = set()

    for raw_url in custom_urls:
        try:
            normalized_url = _normalize_url(raw_url)

            if normalized_url in seen_urls:
                continue

            seen_urls.add(normalized_url)

            source = _fetch_single_url(normalized_url)
            sources.append(source)

        except CustomURLFetchError as exc:
            errors.append(f"{str(raw_url)[:200]}: {str(exc)}")

        except Exception:
            errors.append(
                f"{str(raw_url)[:200]}: Unexpected URL processing error."
            )

    return sources, errors
