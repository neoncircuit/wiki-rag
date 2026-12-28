"""RAG response quality evaluation framework.

Provides multi-dimensional scoring (LLM-as-judge and deterministic metrics)
to evaluate retrieval and generation quality of the RAG pipeline.
"""

from src.evaluation.dataset import EvalDataset, EvalSample
from src.evaluation.generation_evaluator import GenerationEvaluator, GenerationResult
from src.evaluation.judge import BaseJudge, JudgeResult, LLMJudge
from src.evaluation.mlflow_tracker import MLFlowTracker
from src.evaluation.paired_dataset import PairedDataset, PairedEvalSample
from src.evaluation.pipeline_evaluator import EvaluationReport, PipelineEvaluator
from src.evaluation.quality_analyzer import PairedQualityAnalyzer
from src.evaluation.quality_report import QualityAnalysisReport
from src.evaluation.retrieval_evaluator import RetrievalEvaluator, RetrievalResult
from src.evaluation.rubrics import RUBRICS, format_rubric

__all__ = [
    "BaseJudge",
    "EvalDataset",
    "EvalSample",
    "EvaluationReport",
    "GenerationEvaluator",
    "GenerationResult",
    "JudgeResult",
    "LLMJudge",
    "MLFlowTracker",
    "PairedDataset",
    "PairedEvalSample",
    "PairedQualityAnalyzer",
    "PipelineEvaluator",
    "QualityAnalysisReport",
    "RUBRICS",
    "RetrievalEvaluator",
    "RetrievalResult",
    "format_rubric",
]
