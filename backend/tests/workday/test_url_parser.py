import pytest
from scrapers.workday.discovery.url_parser import parse_workday_url


def test_parse_valid_workday_url_with_locale():
    res = parse_workday_url("https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite")
    assert res["origin"] == "https://nvidia.wd5.myworkdayjobs.com"
    assert res["host"] == "nvidia.wd5.myworkdayjobs.com"
    assert res["tenant"] == "nvidia"
    assert res["pod"] == "wd5"
    assert res["site"] == "NVIDIAExternalCareerSite"
    assert res["locale"] == "en-US"
    assert res["career_url"] == "https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite"


def test_parse_valid_workday_url_high_pod_without_locale():
    res = parse_workday_url("https://walmart.wd504.myworkdayjobs.com/WalmartExternal")
    assert res["tenant"] == "walmart"
    assert res["pod"] == "wd504"
    assert res["site"] == "WalmartExternal"
    assert res["locale"] == "en-US"


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite",
        "https://careers.google.com/jobs",
        "https://nvidia.wd5.myworkdayjobs.com/",
        "https://nvidia.wd5.myworkdayjobs.com/en-US/",
        "",
    ],
)
def test_parse_invalid_workday_urls(bad_url):
    with pytest.raises(ValueError):
        parse_workday_url(bad_url)
