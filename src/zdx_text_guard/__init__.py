"""ZDX Text Guard — Unicode and delimiter injection detection."""

__version__ = "0.1.0"

from .detectors import run_pipeline, scan_text

__all__ = ["run_pipeline", "scan_text", "__version__"]
