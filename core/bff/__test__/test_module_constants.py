"""bff 模块 conf / constants 收口回归。"""

from __future__ import annotations

from core.bff.conf import conf, defaults
from core.bff.constants.http import API_VERSION, HTTP_API_MOUNT_PREFIX
from core.bff.constants.job_resources import DATA_RENEW_ALL_RESOURCE, IMPORT_DATA_RESOURCE


def test_http_constants():
    assert HTTP_API_MOUNT_PREFIX == "/api"
    assert API_VERSION == "v1"


def test_job_resource_literals():
    assert DATA_RENEW_ALL_RESOURCE == "*"
    assert IMPORT_DATA_RESOURCE == "import_data"


def test_conf_defaults_loaded():
    base = defaults()
    assert base.get("CORS_ALLOW_CREDENTIALS") is True
    assert "GET" in base.get("CORS_ALLOW_METHODS", [])
    assert isinstance(conf.get("PORT"), int)
    assert conf.get("CORS_ALLOW_ORIGINS")