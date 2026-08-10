"""Earth Engine initialization. The ONLY modules importing `ee` are this one
and ndvi.py — keeps everything else testable offline (CLAUDE.md)."""

import ee

from monitor.settings import settings

_initialized = False


def is_configured() -> bool:
    return bool(settings.gee_service_account and settings.gee_key_path and settings.gee_project)


def initialize() -> None:
    global _initialized
    if _initialized:
        return
    credentials = ee.ServiceAccountCredentials(settings.gee_service_account, settings.gee_key_path)
    ee.Initialize(credentials, project=settings.gee_project)
    _initialized = True
