"""Importing this package registers every adapter."""
from app.platforms import bluesky, facebook, instagram, linkedin, twitter  # noqa: F401
from app.platforms.base import get_adapter, registered_platforms  # noqa: F401
