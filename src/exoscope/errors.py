"""Exception hierarchy. Messages of ``ExoScopeError`` subclasses are safe to show to users."""

from __future__ import annotations


class ExoScopeError(Exception):
    """Base class for expected, user-facing errors (the message is shown in the UI)."""
