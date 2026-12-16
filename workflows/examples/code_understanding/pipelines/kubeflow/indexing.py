import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))

from kfp import dsl  # noqa: E402
from kfp.dsl import Dataset, Input, Metrics, Output  # noqa: E402

# fmt: off
from utils.kubeflow_utils import INDEXING_BASE_IMAGE  # noqa: E402
from utils.kubeflow_utils import (  # noqa: E402
    get_pip_installable_git_url,
    inject_secret_as_env,
)

# fmt: on

_AGENTMESH_INSTALLABLE_URL = get_pip_installable_git_url(
    git_username=os.getenv("GIT_USERNAME"),
    git_token=os.getenv("GIT_TOKEN"),
    repo_url=os.getenv("AGENTMESH_REPO_URL", ""),
    repo_ref=os.getenv("AGENTMESH_REPO_REF", "main"),
    subdirectory="workflows/examples/code_understanding",
)


##############################################################################
# Components
##############################################################################


@inject_secret_as_env(secret_name="code-understanding-env")
@inject_secret_as_env(secret_name="git-credentials")
@dsl.component(base_image=INDEXING_BASE_IMAGE, packages_to_install=[_AGENTMESH_INSTALLABLE_URL])
def graphrag_indexing_op(
    codebase_dir: Input[Dataset],
    graphrag_dir: Output[Dataset],
    result: Output[Metrics],
    git_repo: str = "",
    git_branch: str = "",
    multi_repo: bool = False,
    pipeline_run_id: str = "",
):

    from pipelines.base.indexing import generate_graphrag_index
    from utils.kubeflow_utils import (
        read_from_input_artifact,
        setup_logging,
        write_to_output_artifact,
    )

    setup_logging()

    with (
        read_from_input_artifact(codebase_dir) as tmp_codebase,
        write_to_output_artifact(graphrag_dir) as tmp_graphrag,
    ):

        generate_graphrag_index(
            codebase_path=tmp_codebase,
            graphrag_source_path=tmp_graphrag,
            git_repo=git_repo,
            git_branch=git_branch,
            multi_repo=multi_repo,
            pipeline_run_id=pipeline_run_id,
        )

        result.log_metric("success", 1)


@inject_secret_as_env(secret_name="code-understanding-env")
@inject_secret_as_env(secret_name="git-credentials")
@dsl.component(base_image=INDEXING_BASE_IMAGE, packages_to_install=[_AGENTMESH_INSTALLABLE_URL])
def graphrag_evaluation_op(
    graphrag_dir: Input[Dataset],
    eval_results: Output[Dataset],
    git_repo: str = "",
    git_branch: str = "",
    multi_repo: bool = False,
    pipeline_run_id: str = "",
):

    import logging

    import pandas as pd
    from utils.kubeflow_utils import read_from_input_artifact, setup_logging

    setup_logging()

    if not git_repo or multi_repo:
        logging.info("Skipping evaluation.")
        pd.DataFrame().to_csv(eval_results.path, index=False)
        return

    from pipelines.base.indexing import evaluate_graphrag_index

    with read_from_input_artifact(graphrag_dir) as tmp_graphrag:

        results = evaluate_graphrag_index(
            graphrag_source_path=tmp_graphrag,
            git_repo=git_repo,
            git_branch=git_branch,
            multi_repo=multi_repo,
            pipeline_run_id=pipeline_run_id,
        )

    if isinstance(results, dict):
        df = results.get("results", pd.DataFrame())
    elif isinstance(results, pd.DataFrame):
        df = results
    else:
        df = pd.DataFrame(results or [])
    df.to_csv(eval_results.path, index=False)


@inject_secret_as_env(secret_name="code-understanding-env")
@inject_secret_as_env(secret_name="git-credentials")
@dsl.component(base_image=INDEXING_BASE_IMAGE, packages_to_install=[_AGENTMESH_INSTALLABLE_URL])
def run_indexing_multi_repo_op(
    parent_target_path: str,
    graphrag_dir: Output[Dataset],
    eval_results: Output[Dataset],
    result: Output[Metrics],
    pipeline_run_id: str = "",
):
    """Runs GraphRAG indexing and evaluation across the combined multi-repo codebase."""

    import pandas as pd
    from pipelines.base.indexing import IndexingPipeline
    from utils.kubeflow_utils import setup_logging, write_to_output_artifact

    setup_logging()

    with write_to_output_artifact(graphrag_dir) as tmp_graphrag:
        IndexingPipeline().run_multi_repo(
            parent_target_path,
            graphrag_source_path=tmp_graphrag,
            pipeline_run_id=pipeline_run_id,
        )
        result.log_metric("success", 1)

    pd.DataFrame().to_csv(eval_results.path, index=False)


##############################################################################
# Pipeline
##############################################################################


@dsl.pipeline(name="graphrag-indexing-pipeline")
def _run_pipeline(
    codebase_dir: Input[Dataset],
    git_repo: str = "",
    git_branch: str = "",
    multi_repo: bool = False,
    pipeline_run_id: str = "",
) -> Dataset:

    task = graphrag_indexing_op(
        codebase_dir=codebase_dir,
        git_repo=git_repo,
        git_branch=git_branch,
        multi_repo=multi_repo,
        pipeline_run_id=pipeline_run_id,
    )

    graphrag_evaluation_op(
        graphrag_dir=task.outputs["graphrag_dir"],
        git_repo=git_repo,
        git_branch=git_branch,
        multi_repo=multi_repo,
        pipeline_run_id=pipeline_run_id,
    )

    return task.outputs["graphrag_dir"]


@dsl.pipeline(name="graphrag-indexing-multi-repo-pipeline")
def _run_indexing_multi_repo_pipeline(
    parent_target_path: str, pipeline_run_id: str = ""
) -> Dataset:

    task = run_indexing_multi_repo_op(
        parent_target_path=parent_target_path,
        pipeline_run_id=pipeline_run_id,
    )
    return task.outputs["graphrag_dir"]


##############################################################################
# Pipeline stage
##############################################################################


class IndexingPipeline:
    run = staticmethod(_run_pipeline)
    run_multi_repo = staticmethod(_run_indexing_multi_repo_pipeline)
