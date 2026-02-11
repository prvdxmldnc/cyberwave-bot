def should_autopost_after_category_create(draft_post_text: str | None) -> bool:
    return bool(draft_post_text and draft_post_text.strip())
