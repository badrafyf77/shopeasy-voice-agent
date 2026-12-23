"""Search over ShopEasy's help-center documents (docs/shop-docs): one vector per section, ranked like the FAQ.

The FAQ keeps its own search (search_faq); the docs repeat the policies at length, so they are not indexed twice.
"""

from __future__ import annotations

import logging
from pathlib import Path

from shopeasy.config.settings import REPO_ROOT
from shopeasy.shop.search import SemanticIndex, make_embedder

log = logging.getLogger(__name__)
DOCS = REPO_ROOT / "docs" / "shop-docs"


def corpus() -> list[tuple[str, str]]:
    """(source, text) of every section of every help-center document, each led by its document's title.
    Fixed 600-token chunks mixed 2-3 sections and buried rules (the gift-card refund rule inside a promo-code
    chunk): one section per chunk keeps one topic per hit."""
    items = []
    for path in sorted(DOCS.glob("*.md")):
        title, *sections = path.read_text().split("\n## ")
        items.append((path.name, title))
        for section in sections:
            heading = section.split("\n", 1)[0].strip()
            items.append((f"{path.name} § {heading}", f"{title.splitlines()[0]}\n\n## {section}"))
    return items


def docs_index(model: str, cache_dir: Path | None) -> SemanticIndex | None:
    """None when the docs cannot be embedded (e.g. the daily quota is used up): the shop still starts, and
    search_docs says so. The next start tries again."""
    try:
        return SemanticIndex(
            "docs", corpus(), make_embedder(model), model, cache_dir, make_embedder(model, wait=True)
        )
    except Exception as e:
        log.warning("help-center search is off: %s", e)
        return None
