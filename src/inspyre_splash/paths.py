"""Small path helpers used by examples and package internals."""

from pathlib import Path


def resolve_path(path: str | Path) -> Path:
    """Return an expanded, resolved path without requiring it to exist."""
    return Path(path).expanduser().resolve()


def require_file(path: str | Path, purpose: str = 'file') -> Path:
    """Resolve a path and raise a clear error if the file is missing."""
    resolved = resolve_path(path)
    if not resolved.is_file():
        msg = f'Could not find {purpose}: {resolved}'
        raise FileNotFoundError(msg)
    return resolved

