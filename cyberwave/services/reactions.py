VALID_REACTIONS = {'👍', '❤️', '🔥'}


def normalize_reaction(emoji: str) -> str:
    if emoji not in VALID_REACTIONS:
        raise ValueError('unsupported reaction')
    return emoji


def reaction_unique_key(post_id: int, user_id: int) -> tuple[int, int]:
    return post_id, user_id
