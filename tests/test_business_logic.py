from cyberwave.services.rules import filter_category_recipients, next_access_level


def test_next_access_level_cycle() -> None:
    assert next_access_level('subscribers') == 'private'
    assert next_access_level('private') == 'link'
    assert next_access_level('link') == 'subscribers'


def test_filter_category_recipients() -> None:
    recipients = filter_category_recipients([(1, True), (2, False), (3, True)])
    assert recipients == [1, 3]
