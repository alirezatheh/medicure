class MedicureError(Exception):
    """Base exception for all medicure failures."""


class ValidationError(MedicureError):
    """Raised when inputs, filenames, or matched tracks are invalid."""


class TmdbError(MedicureError):
    """Raised when TMDB API requests fail or return no matching media."""


class MediaToolError(MedicureError):
    """Raised when MediaInfo or mkvmerge fails or is unavailable."""


class ConfigError(MedicureError):
    """Raised when saved CLI configuration is missing or malformed."""
