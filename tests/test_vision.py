from google.genai import errors

from app.services import vision

GOOD = ('{"subject":"red fox","subject_key":"red fox","category":"animal",'
        '"attributes":["snow"],"caption":"A fox.","confidence":0.9}')


class FakeApiError(errors.APIError):
    def __init__(self, code):
        Exception.__init__(self, f"fake {code}")
        self.code = code


def script(monkeypatch, steps):
    queue = list(steps)

    def fake_call(path):
        step = queue.pop(0)
        if isinstance(step, Exception):
            raise step
        return step, 100, 10

    monkeypatch.setattr(vision, "call_model", fake_call)
    monkeypatch.setattr(vision.time, "sleep", lambda seconds: None)


def test_good_output_needs_one_call(monkeypatch):
    script(monkeypatch, [GOOD])
    result = vision.describe_image("x.jpg")
    assert result.analysis is not None and len(result.calls) == 1


def test_bad_output_is_retried_once_then_accepted(monkeypatch):
    script(monkeypatch, ["not json", GOOD])
    result = vision.describe_image("x.jpg")
    assert result.analysis is not None
    assert [c.ok for c in result.calls] == [False, True]


def test_output_that_stays_invalid_is_never_accepted(monkeypatch):
    script(monkeypatch, ["not json", '{"subject": "red fox"}'])
    result = vision.describe_image("x.jpg")
    assert result.analysis is None
    assert result.error == "schema validation failed"
    assert len(result.calls) == 2


def test_rate_limit_is_retried(monkeypatch):
    script(monkeypatch, [FakeApiError(429), GOOD])
    result = vision.describe_image("x.jpg")
    assert result.analysis is not None and len(result.calls) == 2


def test_server_errors_eventually_give_up(monkeypatch):
    script(monkeypatch, [FakeApiError(503)] * 5)
    result = vision.describe_image("x.jpg")
    assert result.analysis is None and len(result.calls) == 5


def test_client_error_is_not_retried(monkeypatch):
    script(monkeypatch, [FakeApiError(400)])
    result = vision.describe_image("x.jpg")
    assert result.analysis is None and len(result.calls) == 1


def test_unexpected_exception_does_not_crash(monkeypatch):
    script(monkeypatch, [RuntimeError("boom")])
    result = vision.describe_image("x.jpg")
    assert result.analysis is None and result.error == "RuntimeError"