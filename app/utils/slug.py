import math
import re
import uuid


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    slug = re.sub(r"[-\s]+", "-", cleaned)
    return slug or f"item-{uuid.uuid4().hex[:8]}"


def estimate_reading_time(content: str) -> int:
    words = len(re.findall(r"\S+", content or ""))
    return max(1, math.ceil(words / 200))
