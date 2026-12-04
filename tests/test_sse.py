from gateway.sse import sse_event


def test_data_only_event():
    assert sse_event({"token": "Haan"}) == 'data: {"token": "Haan"}\n\n'


def test_named_event():
    assert sse_event({"n": 3}, event="done") == 'event: done\ndata: {"n": 3}\n\n'


def test_newline_in_token_stays_on_one_data_line():
    assert sse_event({"token": "a\nb"}) == 'data: {"token": "a\\nb"}\n\n'
