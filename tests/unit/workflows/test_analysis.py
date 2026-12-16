import asyncio
import sys
from types import ModuleType
from unittest.mock import AsyncMock

import pytest
from pipelines.base import analysis, data_generation


def install_analysis_stubs(monkeypatch, *, missing_index=False):
    logged_results = []
    analyzer_instances = []

    loader_module = ModuleType("loaders.default_asset_loader")

    class FakeLoader:
        RESULTS_PATH_PREFIX_PIPELINES = "results/pipelines"
        RESULTS_PATH_PREFIX_ADHOC_QUERIES = "results/adhoc_queries"

        def __init__(self, namespace=None):
            pass

        @staticmethod
        def get_log_results_artifact_path(prefix, git_slug=None, multi_repo=False):
            suffix = "multi-repo" if multi_repo else git_slug
            return f"{prefix}/{suffix}"

        def log_results(self, *args, **kwargs):
            logged_results.append((args, kwargs))

    loader_module.DefaultAssetLoader = FakeLoader
    monkeypatch.setitem(sys.modules, "loaders.default_asset_loader", loader_module)

    graphrag_module = ModuleType("utils.graphrag_utils")

    class FakeAnalyzer:
        def __init__(self, source_path, git_slug="", multi_repo=False, pipeline_run_id=""):
            analyzer_instances.append((source_path, git_slug, multi_repo))

        @staticmethod
        def download_graphrag_directory(**kwargs):
            if missing_index:
                raise FileNotFoundError("index not found")

        async def generate_migration_report(self):
            return "migration report"

        async def query_with_llm(self, *args, **kwargs):
            return "query answer", None

    graphrag_module.DependencyAnalyzer = FakeAnalyzer
    monkeypatch.setitem(sys.modules, "utils.graphrag_utils", graphrag_module)
    return logged_results, analyzer_instances


def test_analysis_generates_and_logs_report(monkeypatch):
    logged_results, analyzer_instances = install_analysis_stubs(monkeypatch)
    monkeypatch.setattr(
        data_generation,
        "generate_git_slug",
        lambda repo, branch: "example-repo-main",
    )

    report = analysis.AnalysisPipeline().run(
        graphrag_source_path="graph/source",
        git_repo="https://github.com/example/repo",
        git_branch="main",
    )

    assert report == "migration report"
    assert analyzer_instances == [("graph/source", "example-repo-main", False)]
    assert logged_results[0][0] == ("migration_report_example-repo-main.md",)
    assert logged_results[0][1]["content"] == "migration report"
    assert logged_results[0][1]["tags"] == {
        "git_slug": "example-repo-main",
        "multi_repo": False,
        "category": "analysis",
    }


def test_adhoc_query_reports_missing_multi_repo_index(monkeypatch):
    logged_results, analyzer_instances = install_analysis_stubs(
        monkeypatch,
        missing_index=True,
    )

    result = analysis.AnalysisPipeline().run_adhoc_query(question="What changed?")

    assert "no multi-repository knowledge graph was found" in result
    assert analyzer_instances == []
    assert logged_results == []


def test_adhoc_query_logs_answer_with_its_own_category(monkeypatch):
    logged_results, _ = install_analysis_stubs(monkeypatch)

    result = analysis.AnalysisPipeline().run_adhoc_query(
        question="What changed?", pipeline_run_id="selected-kfp"
    )

    assert result.strip() == "query answer"
    assert logged_results[0][1]["artifact_path"] == "results/adhoc_queries/multi-repo"
    assert logged_results[0][1]["tags"] == {
        "category": "adhoc-query",
        "git_slug": "",
        "multi_repo": True,
        "pipeline_run_id": "selected-kfp",
    }


@pytest.mark.parametrize("edge, valid", [("repo1 --> repo2", True), ("repo1 --> repo3", False)])
def test_combined_diagram_uses_indexed_urls_and_validates_response(edge, valid):
    from utils.graphrag_utils import DependencyAnalyzer

    urls = ["https://github.com/example/timetable", "https://github.com/example/train"]
    diagram = f'```mermaid\ngraph TD\nrepo1["{urls[0]}"]\nrepo2["{urls[1]}"]\n{edge}\n```'
    analyzer = DependencyAnalyzer.__new__(DependencyAnalyzer)
    analyzer.query_with_llm = AsyncMock(side_effect=["The URLs are missing.", diagram])
    query = analyzer._query_repository_diagram("Generate a repository diagram.", urls)

    if valid:
        assert asyncio.run(query) == diagram
    else:
        with pytest.raises(ValueError, match="failed Mermaid validation after two attempts"):
            asyncio.run(query)
    assert analyzer.query_with_llm.await_count == 2
    for call in analyzer.query_with_llm.await_args_list:
        assert all(url in call.args[0] for url in urls)
