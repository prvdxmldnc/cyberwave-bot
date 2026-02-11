from cyberwave.services.links import category_bot_link, profile_bot_link


def test_profile_bot_link() -> None:
    assert profile_bot_link('mybot', 'abc') == 'https://t.me/mybot?start=u_abc'


def test_category_bot_link() -> None:
    assert category_bot_link('mybot', 'xyz') == 'https://t.me/mybot?start=c_xyz'
