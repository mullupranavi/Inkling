"""Pick the digest: rank + interest boost, with a per-category cap so it stays varied."""
from collections import Counter

from app.core.config import get_settings
from app.models import Story


def _follows(st: Story, companies: set[int]) -> bool:
    return any(link.company_id in companies for link in st.company_links)


def pick_digest(candidates: list[Story], interests: set[str], companies: set[int] | None = None,
                size: int | None = None) -> list[tuple[Story, bool]]:
    """Return up to `size` (story, is_for_you) pairs from rank-sorted candidates.

    Stories in the user's interests get INTEREST_BOOST extra points; stories about a company they
    follow get COMPANY_BOOST. No category may take more than MAX_PER_CATEGORY_IN_DIGEST slots,
    unless there aren't enough other stories.
    """
    s = get_settings()
    size = size or s.digest_size
    companies = companies or set()

    def score(st: Story) -> float:
        return (st.rank_score + (s.interest_boost if st.category in interests else 0)
                + (s.company_boost if _follows(st, companies) else 0))

    scored = sorted(candidates, key=score, reverse=True)
    picked: list[Story] = []
    per_cat: Counter = Counter()
    for st in scored:
        if len(picked) == size:
            break
        if per_cat[st.category] < s.max_per_category_in_digest:
            picked.append(st)
            per_cat[st.category] += 1
    for st in scored:  # top up if the cap left the digest short
        if len(picked) == size:
            break
        if st not in picked:
            picked.append(st)
    return [(st, st.category in interests or _follows(st, companies)) for st in picked]
