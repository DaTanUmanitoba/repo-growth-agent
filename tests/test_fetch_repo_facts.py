import pytest

from fetch_repo_facts import FetchError, parse_repo_ref


@pytest.mark.parametrize(
    "ref,expected",
    [
        ("https://github.com/DaTanUmanitoba/CiteScan", ("DaTanUmanitoba", "CiteScan")),
        ("http://github.com/DaTanUmanitoba/CiteScan", ("DaTanUmanitoba", "CiteScan")),
        ("https://www.github.com/DaTanUmanitoba/CiteScan", ("DaTanUmanitoba", "CiteScan")),
        ("github.com/DaTanUmanitoba/CiteScan", ("DaTanUmanitoba", "CiteScan")),
        ("DaTanUmanitoba/CiteScan", ("DaTanUmanitoba", "CiteScan")),
        ("DaTanUmanitoba/CiteScan/", ("DaTanUmanitoba", "CiteScan")),
        ("https://github.com/DaTanUmanitoba/CiteScan/", ("DaTanUmanitoba", "CiteScan")),
        ("https://github.com/DaTanUmanitoba/CiteScan.git", ("DaTanUmanitoba", "CiteScan")),
        ("  DaTanUmanitoba/CiteScan  ", ("DaTanUmanitoba", "CiteScan")),
    ],
)
def test_parse_repo_ref_accepts_common_formats(ref, expected):
    assert parse_repo_ref(ref) == expected


@pytest.mark.parametrize(
    "bad_ref",
    [
        "not-a-repo-ref",
        "https://gitlab.com/owner/repo",
        "owner/repo/extra",
        "",
    ],
)
def test_parse_repo_ref_rejects_invalid_formats(bad_ref):
    with pytest.raises(FetchError):
        parse_repo_ref(bad_ref)
