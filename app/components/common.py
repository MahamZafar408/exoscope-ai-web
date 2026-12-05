"""Shared cached loaders, banners and error handling for all pages."""

from __future__ import annotations

import logging

import streamlit as st

from exoscope import config
from exoscope.errors import ExoScopeError
from exoscope.fetch import fetch_light_curve
from exoscope.inference import ModelBundle, ModelLoadError, load_model
from exoscope.io import LightCurve
from exoscope.koi import KoiEntry, load_koi_table, lookup_kic

logger = logging.getLogger(__name__)


@st.cache_resource(show_spinner="Loading model…")
def get_bundle() -> ModelBundle:
    """Load the model once per server process."""
    return load_model()


def load_bundle_or_stop() -> ModelBundle:
    """Return the model bundle, or show a friendly error and stop the page."""
    try:
        return get_bundle()
    except ModelLoadError as exc:
        st.error(str(exc))
        st.stop()
    raise RuntimeError("unreachable")  # pragma: no cover


def stub_banner(bundle: ModelBundle) -> None:
    """Prominent, non-dismissible banner shown whenever the placeholder model is active."""
    if bundle.is_stub:
        st.error(f"⚠️ **{config.STUB_BANNER}**")


@st.cache_data(show_spinner=False, max_entries=16)
def cached_fetch(kic: int) -> LightCurve:
    """MAST download (also cached on disk by ``exoscope.fetch``)."""
    return fetch_light_curve(kic)


@st.cache_data(show_spinner=False, ttl=3600)
def cached_lookup(kic: int) -> list[KoiEntry]:
    """KOI rows for a star (downloads the table on first use)."""
    return lookup_kic(kic, load_koi_table())


def show_error(exc: Exception) -> None:
    """Show a user-facing message; unexpected errors are logged, never displayed raw."""
    if isinstance(exc, ExoScopeError):
        st.error(str(exc))
    else:
        logger.exception("Unexpected error", exc_info=exc)
        st.error("Something went wrong while processing this request. Please try again.")
