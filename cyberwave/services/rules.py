
def next_access_level(current: str) -> str:
    order = ['subscribers', 'private', 'link']
    idx = order.index(current)
    return order[(idx + 1) % len(order)]


def filter_category_recipients(recipient_pairs: list[tuple[int, bool]]) -> list[int]:
    return [subscriber_id for subscriber_id, enabled in recipient_pairs if enabled]


def compute_recipient_ids(
    is_offtopic: bool,
    active_subscriber_ids: list[int],
    category_enabled_rows: list[tuple[int, bool]],
) -> list[int]:
    if is_offtopic:
        return active_subscriber_ids
    return [subscriber_id for subscriber_id, enabled in category_enabled_rows if enabled]


def can_create_access_request(last_status: str | None) -> bool:
    return last_status in {None, 'rejected', 'approved'}
