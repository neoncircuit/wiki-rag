"""MLFlow tracking wrapper for evaluation runs.

Logs evaluation parameters, per-query metrics, and aggregate metrics
to MLFlow.  Defaults to local file-based tracking so it works without
a server.
"""

from __future__ import annotations

from src.evaluation.pipeline_evaluator import EvaluationReport
from src.utils.logger import get_logger

logger = get_logger(__name__)


class MLFlowTracker:
    """Logs evaluation metrics to MLFlow.

    Defaults to local file-based tracking (``mlruns/`` directory).
    Set ``tracking_uri`` in config to point to a remote server.

    Attributes:
        experiment_name: MLFlow experiment name.
        tracking_uri: MLFlow tracking URI.
    """

    def __init__(
        self,
        experiment_name: str = "wiki-rag-evaluation",
        tracking_uri: str | None = None,
    ) -> None:
        """Initialize the tracker.

        Args:
            experiment_name: Name of the MLFlow experiment.
            tracking_uri: MLFlow tracking URI.  Defaults to local
                ``mlruns/`` directory.
        """
        self.experiment_name = experiment_name
        self.tracking_uri = tracking_uri

    def log_run(
        self,
        report: EvaluationReport,
        extra_params: dict[str, str | int] | None = None,
    ) -> str | None:
        """Log an evaluation report to MLFlow.

        Logs parameters (wiki, model, pipeline mode), per-query
        metrics, and aggregate metrics.

        Args:
            report: The evaluation report to log.
            extra_params: Additional run parameters, such as the dataset hash.

        Returns:
            The MLFlow run ID, or ``None`` if MLFlow is not available.
        """
        try:
            import mlflow
        except ImportError:
            logger.warning(
                "mlflow is not installed. Install with: pip install mlflow. Skipping MLFlow logging.",
            )
            return None

        if self.tracking_uri:
            mlflow.set_tracking_uri(self.tracking_uri)

        mlflow.set_experiment(self.experiment_name)

        with mlflow.start_run(run_name=f"eval-{report.run_id}") as run:
            mlflow.log_params(
                {
                    "wiki_id": report.wiki_id,
                    "pipeline_mode": report.pipeline_mode,
                    "model": report.model,
                    "judge_model": report.judge_model,
                    "num_samples": report.num_samples,
                    **(extra_params or {}),
                }
            )

            for metric_name, value in report.mean_scores.items():
                mlflow.log_metric(f"mean_{metric_name}", value)

            for difficulty, scores in report.scores_by_difficulty.items():
                for metric_name, value in scores.items():
                    mlflow.log_metric(f"{difficulty}_{metric_name}", value)

            for i, q in enumerate(report.per_query_results):
                if "scores" in q:
                    for key, val in q["scores"].items():
                        mlflow.log_metric(f"q_{q['id']}_{key}", float(val))
                    continue
                prefix = f"q{i}"
                for key in ("source_recall", "source_precision", "mrr"):
                    val = q.get("retrieval", {}).get(key, 0.0)
                    mlflow.log_metric(f"{prefix}_{key}", val)
                gen = q.get("generation", {})
                if gen:
                    for key in (
                        "faithfulness",
                        "relevance",
                        "completeness",
                        "entity_accuracy_exact",
                        "key_fact_coverage",
                    ):
                        val = gen.get(key, 0.0)
                        mlflow.log_metric(f"{prefix}_{key}", float(val))

            logger.info("MLFlow run %s logged", run.info.run_id)
            return run.info.run_id
