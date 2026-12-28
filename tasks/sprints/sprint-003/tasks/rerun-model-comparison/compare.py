"""Compare chat models on newcomer and paired questions.

Run from ``apps/backend-py``.  ``generate MODEL`` stores the answers and the
exact context each answer was written from.  ``judge MODEL`` scores them with
a judge that is not a candidate and logs the run to MLflow.  ``rescore MODEL``
reapplies the current parser and answer rules to stored results.
"""

import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, ".")

from src.evaluation.cli import _create_llm, _ensure_hybrid_index, _load_wiki_config
from src.evaluation.generation_evaluator import GenerationEvaluator
from src.evaluation.judge import LLMJudge
from src.evaluation.mlflow_tracker import MLFlowTracker
from src.evaluation.newcomer_analyzer import analyze_newcomers, contains_phrase
from src.evaluation.newcomer_dataset import NewcomerDataset, resolve_newcomer_dataset_path
from src.evaluation.paired_dataset import PairedDataset, resolve_paired_dataset_path
from src.evaluation.pipeline_evaluator import PipelineEvaluator
from src.indexing.vector_store import VectorStore
from src.pipeline.rag_pipeline import RAGPipeline
from src.utils.paths import data_path

WIKI = "squid-game"
JUDGE = "granite4.1:8b"
REPEATS = 3
NUMBER_RE = re.compile(r"\b(?:player(?:\s+number)?|number)\s+#?(\d{1,3})\b", re.IGNORECASE)


def output_path(model: str) -> Path:
    """Return the results file for a model.

    Args:
        model: Ollama model name.

    Returns:
        Path under the git-ignored results folder.
    """
    return Path(data_path("eval", "results", f"newcomer_compare_{model.replace(':', '_')}.json"))


def invented_numbers(answer: str, evidence: str) -> list[str]:
    """Return player numbers in the answer that the evidence never mentions.

    Args:
        answer: Generated answer.
        evidence: Question and context.

    Returns:
        Unsupported player numbers.
    """
    known = {int(n) for n in re.findall(r"\d+", evidence)}
    return sorted({n for n in NUMBER_RE.findall(answer) if int(n) not in known})


def config_for(model: str) -> dict[str, Any]:
    """Return the wiki configuration with another chat model.

    Args:
        model: Ollama model name.

    Returns:
        Merged configuration.
    """
    config = _load_wiki_config(WIKI)
    return {**config, "llm": {**config.get("llm", {}), "model": model}}


def generate(model: str) -> None:
    """Answer every question and store answers, context and rule scores.

    Args:
        model: Ollama model name.
    """
    config = config_for(model)
    store = VectorStore()
    mode = _ensure_hybrid_index(WIKI, store, config, "naive")
    pipeline = RAGPipeline(
        llm=_create_llm("ollama", config), vector_store=store, default_top_k=5, retrieval_mode=mode, config=config
    )
    seen: dict[str, str] = {}
    original = pipeline._format_context

    def capture(chunks: list[dict[str, Any]]) -> str:
        """Keep the context that is sent to the model."""
        seen["context"] = original(chunks)
        return seen["context"]

    pipeline._format_context = capture
    log: list[dict[str, Any]] = []

    def query(wiki_id: str, question: str, top_k: int) -> dict[str, Any]:
        """Run the pipeline and record the answer with its context."""
        seen["context"] = ""
        result = pipeline.query(wiki_id, question, top_k=top_k)
        # The glossary footer is our text, not the model's.
        answer = result["answer"].split("\n\nTerms used:")[0]
        log.append({"question": question, "answer": answer, "context": seen["context"]})
        return result

    questions = NewcomerDataset(resolve_newcomer_dataset_path(WIKI)).for_wiki(WIKI, None)
    report = analyze_newcomers(questions, WIKI, query, model, mode, top_k=5, repeats=REPEATS)
    PipelineEvaluator.save_results(report, str(output_path(model)))
    newcomer_log = list(log)
    log.clear()
    for pair in PairedDataset(resolve_paired_dataset_path(WIKI)).for_wiki(WIKI):
        for variant in ("specific", "vague"):
            for _ in range(REPEATS):
                query(WIKI, pair.to_eval_sample(variant).question, 5)
                log[-1].update(id=pair.id, variant=variant)
    data = json.loads(output_path(model).read_text("utf-8"))
    data.update(newcomer_log=newcomer_log, paired_log=log)
    output_path(model).write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")


def judge(model: str) -> None:
    """Score stored answers and log the run to MLflow.

    Args:
        model: Ollama model name.
    """
    data = json.loads(output_path(model).read_text("utf-8"))
    scorer = LLMJudge(llm=_create_llm("ollama", config_for(JUDGE)))
    samples = {pair.id: pair for pair in PairedDataset(resolve_paired_dataset_path(WIKI)).for_wiki(WIKI)}
    for row in data["newcomer_log"] + data["paired_log"]:
        row["invented"] = invented_numbers(row["answer"], f"{row['question']}\n{row['context']}")
        if not row["context"]:
            continue
        verdict = scorer.score(
            "faithfulness", question=row["question"], generated_answer=row["answer"], context=row["context"]
        )
        row["faithfulness"], row["reason"] = verdict.score, verdict.reasoning
        if "id" in row:
            sample = samples[row["id"]].to_eval_sample(row["variant"])
            row["key_facts"] = GenerationEvaluator._compute_key_fact_coverage(sample.key_facts, row["answer"])
    output_path(model).write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    log_summary(model, data)


def rescore(model: str) -> None:
    """Apply the current score parser and answer rules to stored results.

    Judge replies without any score are left out of the averages.

    Args:
        model: Ollama model name.
    """
    data = json.loads(output_path(model).read_text("utf-8"))
    for row in data["newcomer_log"] + data["paired_log"]:
        if row.get("faithfulness") == 0:
            match = LLMJudge._SCORE_PATTERN.search(row["reason"])
            row["faithfulness"] = min(int(match.group(1)), 10) if match else None
    samples = {s.id: s for s in NewcomerDataset(resolve_newcomer_dataset_path(WIKI)).for_wiki(WIKI, None)}
    groups: dict[str, list[float]] = {}
    for item in data["per_query"]:
        sample = samples[item["id"]]
        for run in item["runs"]:
            if sample.expected_behavior == "answer":
                text = run["answer"]
                passed = all(contains_phrase(text, p) for p in sample.must_include)
                passed = passed and not any(contains_phrase(text, p) for p in sample.must_not_include)
                run["scores"]["answer_pass"] = float(passed and not run["scores"]["avoided_source_cited"])
        item["scores"]["answer_pass"] = sum(r["scores"]["answer_pass"] for r in item["runs"]) / len(item["runs"])
        for name in (item["split"], f"{item['split']}_{item['category']}"):
            groups.setdefault(name, []).append(item["scores"]["answer_pass"])
    for name, values in groups.items():
        data["scores_by_difficulty"][name]["answer_pass"] = sum(values) / len(values)
    output_path(model).write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    log_summary(model, data)


def log_summary(model: str, data: dict[str, Any]) -> None:
    """Print the summary metrics and log them to MLflow.

    Args:
        model: Ollama model name.
        data: Stored results with judge scores.
    """
    import mlflow

    def mean(rows: list[dict[str, Any]], key: str) -> float:
        """Average a metric over the rows that have it."""
        values = [row[key] for row in rows if row.get(key) is not None]
        return sum(values) / len(values)

    groups = data["scores_by_difficulty"]
    paired = {v: [row for row in data["paired_log"] if row["variant"] == v] for v in ("specific", "vague")}
    metrics = {f"{name}_answer_pass": scores["answer_pass"] for name, scores in groups.items()}
    metrics["newcomer_faithfulness"] = mean(data["newcomer_log"], "faithfulness")
    for variant, rows in paired.items():
        metrics[f"{variant}_faithfulness"] = mean(rows, "faithfulness")
        metrics[f"{variant}_key_facts"] = mean(rows, "key_facts")
    metrics["invented_player_numbers"] = sum(len(r["invented"]) for r in data["newcomer_log"] + data["paired_log"])
    latencies = [run["latency_ms"] for q in data["per_query"] for run in q["runs"] if run["latency_ms"] > 50]
    metrics["median_latency_ms"] = sorted(latencies)[len(latencies) // 2]
    tracker = MLFlowTracker(tracking_uri=_load_wiki_config(WIKI).get("evaluation", {}).get("mlflow_tracking_uri"))
    if tracker.tracking_uri:
        mlflow.set_tracking_uri(tracker.tracking_uri)
    mlflow.set_experiment(tracker.experiment_name)
    with mlflow.start_run(run_name=f"newcomer-compare-{model.replace(':', '-')}") as run:
        mlflow.log_params({"analysis": "newcomer-compare", "model": model, "judge_model": JUDGE, "repeats": REPEATS})
        mlflow.log_metrics(metrics)
        print(model, run.info.run_id, json.dumps({key: round(value, 3) for key, value in metrics.items()}))


if __name__ == "__main__":
    {"generate": generate, "judge": judge, "rescore": rescore}[sys.argv[1]](sys.argv[2])
