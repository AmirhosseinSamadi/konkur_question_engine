"""Source-traced, unreviewed OCR question candidates; no database or importer."""

from konkur.segmentation.engine import segment
from konkur.segmentation.regions import load_regions

__all__ = ["load_regions", "segment"]
