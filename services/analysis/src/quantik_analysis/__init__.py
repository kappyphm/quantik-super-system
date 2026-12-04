"""Engine phân tích sâu 1 mã (on-demand, không lưu giá, không cross-sectional)."""

from quantik_analysis.config import AnalysisConfig
from quantik_analysis.pipeline import AnalysisReport, analyze

__all__ = ["AnalysisConfig", "AnalysisReport", "analyze"]
