import json
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

from gitlab_integration.client import fetch_raw
from gitlab_integration.transport import GitLab

ROOT = Path(__file__).resolve().parents[1] / "examples"
BASE = "https://gitlab.example.org"
PROJECT = "/projects/7"
MRS = PROJECT + "/merge_requests"
FIRST = MRS + "/1/diffs"


def test_http_with_token_stops_before_request():
    session = Mock()
    with pytest.raises(ValueError, match="HTTPS") as err:
        fetch_raw("http://gitlab.example.org", 7, token="test-token", session=session)
    assert "test-token" not in str(err.value)
    session.get.assert_not_called()
    session.close.assert_not_called()


def test_http_rejection_closes_owned_session(monkeypatch):
    session = Mock()
    monkeypatch.setattr(requests, "Session", lambda: session)
    with pytest.raises(ValueError, match="HTTPS"):
        fetch_raw("HTTP://gitlab.example.org", 7, token="test-token")
    session.get.assert_not_called()
    session.close.assert_called_once_with()


def test_anonymous_http_sends_no_token():
    session = Mock()
    session.get.return_value = response({"id": 7})
    client = GitLab("http://gitlab.example.org", None, session)
    client.get(PROJECT)
    assert session.get.call_args.kwargs["headers"] == {}


def response(data, status=200, **headers):
    result = Mock(status_code=status, headers=headers)
    result.json.return_value = data
    return result


@pytest.fixture
def pages():
    raw = json.loads((ROOT / "raw.json").read_text(encoding="utf-8"))
    data = {
        (PROJECT, 1): response({"id": 7, "name": "Shop", "namespace": {
            "id": 2, "kind": "group", "name": "Demo", "parent_id": None}}),
        (PROJECT + "/releases", 1): response([
            {"tag_name": "v1", "released_at": raw["releases"][0]["released_at"]}]),
    }
    rows = []
    for mr in raw["merge_requests"]:
        iid = mr["mr_id"]
        row = {key: mr[key] for key in ("state", "target_branch", "created_at",
                                        "merged_at", "web_url", "project_id")}
        row.update(iid=iid, id=900 + iid, author={"id": mr["author_id"]},
                   merge_user={"id": mr["merge_user_id"]} if mr["merged_at"] else None)
        rows.append(row)
        data[(f"{MRS}/{iid}/diffs", 1)] = response(mr["files"])
    data[MRS, 1] = response(rows[:3], **{"X-Next-Page": "2"})
    data[MRS, 2] = response(rows[3:])
    return data


def fetch(pages, mapping=None, token=None):
    session = Mock()

    def get(url, *, params, headers, timeout, allow_redirects):
        assert url.startswith(BASE + "/api/v4/")
        assert headers == ({"PRIVATE-TOKEN": token} if token else {})
        assert not allow_redirects and timeout
        path = url.removeprefix(BASE + "/api/v4")
        if path == MRS:
            assert params["scope"] == params["state"] == "all"
        return pages[path, params.get("page", 1)]

    session.get.side_effect = get
    result = fetch_raw(BASE + "/", 7, token=token, session=session, release_map=mapping)
    session.close.assert_not_called()
    return result


def test_raw_contract(pages):
    expected = json.loads((ROOT / "raw.json").read_text(encoding="utf-8"))
    data = fetch(pages, {"v1": [1, 2, 3, 4]}, token="test-token")
    assert "test-token" not in str(data)
    assert data["captured_at"].endswith("Z")
    data["captured_at"] = expected["captured_at"]
    assert data == expected


def test_namespace_author_and_unknown_release(pages):
    pages[PROJECT, 1].json.return_value["namespace"]["kind"] = "user"
    pages[MRS, 1].json.return_value[0]["author"] = None
    data = fetch(pages, {"v1": [99], "future": []})
    assert data["groups"] == [] and data["projects"][0]["group_id"] is None
    assert data["merge_requests"][0]["author_id"] is None
    assert not data["releases"][0]["membership_known"]
    assert data["releases"][0]["mr_ids"] == []
    assert {w["code"] for w in data["warnings"]} == {
        "missing_member", "unknown_membership", "missing_release"}
    assert fetch(pages, {"v1": []})["releases"][0]["membership_known"]


def test_parent_and_paginated_diffs(pages):
    pages[PROJECT, 1].json.return_value["namespace"]["parent_id"] = 1
    pages["/groups/1", 1] = response({"id": 1, "name": "Root"})
    pages[FIRST, 1].headers["Link"] = f'<{BASE}/api/v4{FIRST}?page=2>; rel="next"'
    pages[FIRST, 2] = response([{"new_path": "second.py", "too_large": True}])
    data = fetch(pages, {"v1": [1, 2, 3, 4]})
    assert data["groups"][1]["name"] == "Root"
    mr = data["merge_requests"][0]
    assert len(mr["files"]) == 2 and mr["files_complete"]
    assert mr["files"][1]["diff"] is None
    assert mr["files"][1]["too_large"]
    assert not data["warnings"]


def test_failed_diff_keeps_first_page_and_known_empty(pages):
    pages[FIRST, 1].headers["X-Next-Page"] = "2"
    pages[FIRST, 2] = response(None, 404)
    pages[MRS + "/2/diffs", 1] = response([])
    first, second, *_ = fetch(pages)["merge_requests"]
    assert len(first["files"]) == 1 and not first["files_complete"]
    assert second["files_complete"] and not second["files"]


def test_unauthorized_token_and_restricted_diff(pages):
    pages[FIRST, 1] = response(None, 403)
    data = fetch(pages)
    assert not data["merge_requests"][0]["files_complete"]
    assert data["warnings"][0]["mr_id"] == 1
    pages[FIRST, 1] = response(None, 401)
    with pytest.raises(RuntimeError, match="401"):
        fetch(pages)


def test_rename_and_missing_diff(pages):
    pages[FIRST, 1] = response([
        {"old_path": "a.py", "new_path": "b.py", "renamed_file": True, "diff": ""},
        {"new_path": "c.py", "collapsed": True},
    ])
    mr = fetch(pages)["merge_requests"][0]
    assert mr["files"][0]["diff"] == ""
    assert mr["files"][1]["diff"] is None
    assert mr["files"][1]["collapsed"] and mr["files_complete"]


@pytest.mark.parametrize("name", ["vendor/lib.py", "docs/manual.md", "src/large.py"])
def test_unavailable_content_keeps_known_file_in_raw_list(pages, name):
    pages[FIRST, 1].json.return_value.append(
        {"old_path": name, "new_path": name, "diff": None, "too_large": True}
    )
    raw = fetch(pages, {"v1": [1, 2, 3, 4]})
    mr = raw["merge_requests"][0]
    assert mr["files_complete"] and not raw["warnings"]
    assert mr["files"][-1]["new_path"] == name
    assert mr["files"][-1]["too_large"] and mr["files"][-1]["diff"] is None


def test_missing_page_after_excluded_path_is_still_incomplete(pages):
    pages[FIRST, 1] = response([{"new_path": "vendor/lib.py", "too_large": True}],
                               **{"X-Next-Page": "2"})
    pages[FIRST, 2] = response(None, 403)
    raw = fetch(pages, {"v1": [1, 2, 3, 4]})
    assert not raw["merge_requests"][0]["files_complete"]
    assert raw["warnings"][0]["code"] == "incomplete_diff"
    assert raw["warnings"][0]["mr_id"] == 1


def test_missing_path_marks_list_incomplete(pages):
    pages[FIRST, 1].json.return_value.append({"new_path": None, "diff": None})
    raw = fetch(pages, {"v1": [1, 2, 3, 4]})
    assert not raw["merge_requests"][0]["files_complete"]
    assert raw["warnings"][0]["code"] == "incomplete_diff"


@pytest.mark.parametrize("name, page_lost, complete, codes", [
    ("vendor/lib.py", False, True, ["excluded_file"]),
    ("src/large.py", False, False, ["incomplete_diff"]),
    ("vendor/lib.py", True, False, ["excluded_file", "incomplete_diff"]),
])
def test_coverage_after_analytics_selection(pages, name, page_lost, complete, codes):
    parser = pytest.importorskip("analytics.diff_parser", reason="Нужен парсер из PR № 1")
    pages[FIRST, 1].json.return_value.append(
        {"old_path": name, "new_path": name, "diff": None, "too_large": True}
    )
    if page_lost:
        pages[FIRST, 1].headers["X-Next-Page"] = "2"
        pages[FIRST, 2] = response(None, 403)
    measured = parser.measure_snapshot(fetch(pages, {"v1": [1, 2, 3, 4]}))
    assert measured["merge_requests"][0]["files_complete"] is complete
    assert sorted(w["code"] for w in measured["warnings"]) == codes


@pytest.mark.parametrize("status", [401, 403, 404, 302])
def test_fatal_status(pages, status):
    pages[MRS, 1] = response("secret", status)
    with pytest.raises(RuntimeError, match=str(status)) as failure:
        fetch(pages, token="secret")
    assert "secret" not in str(failure.value)


def test_pagination_loop_and_external_link(pages):
    pages[MRS, 2].headers["X-Next-Page"] = "1"
    with pytest.raises(RuntimeError, match="цикл"):
        fetch(pages)
    pages[MRS, 1].headers = {"Link": '<https://other.invalid/?page=2>; rel="next"'}
    with pytest.raises(RuntimeError, match="Внешняя"):
        fetch(pages)


def test_pagination_without_headers(monkeypatch, pages):
    monkeypatch.setattr("gitlab_integration.transport.PAGE_SIZE", 3)
    pages[MRS, 1].headers = {}
    pages[MRS, 3] = response([])
    assert len(fetch(pages)["merge_requests"]) == 6
    pages[MRS, 2] = pages[MRS, 1]
    with pytest.raises(RuntimeError, match="повторно"):
        fetch(pages)


def test_invalid_json(pages):
    pages[MRS, 1].json.side_effect = ValueError("private response")
    with pytest.raises(RuntimeError, match="JSON"):
        fetch(pages)


def test_bounded_retry(monkeypatch):
    wait = Mock()
    monkeypatch.setattr("gitlab_integration.transport.sleep", wait)
    session = Mock()
    session.get.side_effect = [response(None, 429, **{"Retry-After": "2"}),
                               response(None, 503), response([])]
    client = GitLab(BASE, None, session)
    assert list(client.rows(MRS)) == []
    assert wait.call_args_list[0].args == (2,)
    session.get.reset_mock()
    session.get.side_effect = requests.Timeout("private response")
    with pytest.raises(RuntimeError, match="недоступен"):
        client.get(PROJECT)
    assert session.get.call_count == 3
