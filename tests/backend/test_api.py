from backend.api import bridge_method
from backend.errors import AppError, ErrorCode


def test_ping_returns_ok_envelope(api):
    assert api.ping() == {"ok": True, "data": "pong"}


def test_app_error_becomes_error_envelope():
    @bridge_method
    def fails():
        raise AppError(ErrorCode.VALIDATION, "Hours must be between 0.25 and 24.", "hours")

    assert fails() == {
        "ok": False,
        "error": {
            "code": "VALIDATION",
            "message": "Hours must be between 0.25 and 24.",
            "field": "hours",
        },
    }


def test_unknown_exception_becomes_internal():
    @bridge_method
    def crashes():
        raise RuntimeError("boom")

    result = crashes()
    assert result["ok"] is False
    assert result["error"]["code"] == "INTERNAL"
    assert "boom" not in result["error"]["message"]
