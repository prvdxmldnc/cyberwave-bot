
def next_access_level(current: str) -> str:
    order = ['subscribers', 'private', 'link']
    idx = order.index(current)
    return order[(idx + 1) % len(order)]


def filter_category_recipients(recipient_pairs: list[tuple[int, bool]]) -> list[int]:
    return [subscriber_id for subscriber_id, enabled in recipient_pairs if enabled]
