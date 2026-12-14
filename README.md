# Modernize Legacy Applications with Agentic Code Understanding

Analyze legacy code with GraphRAG on Red Hat OpenShift AI to uncover dependencies, ask questions about the codebase, and plan a safer migration.

## Table of contents

- [Detailed description](#detailed-description)
  - [Who is this for?](#who-is-this-for)
  - [Why code understanding matters for modernization](#why-code-understanding-matters-for-modernization)
  - [What this quickstart provides](#what-this-quickstart-provides)
  - [What you'll do](#what-youll-do)
  - [Architecture diagrams](#architecture-diagrams)
- [Requirements](#requirements)
  - [Minimum hardware requirements](#minimum-hardware-requirements)
  - [Minimum software requirements](#minimum-software-requirements)
  - [Required user permissions](#required-user-permissions)
- [Deploy](#deploy)
  - [1. Clone the repository](#1-clone-the-repository)
  - [2. Configure the environment](#2-configure-the-environment)
  - [3. Install on OpenShift AI](#3-install-on-openshift-ai)
  - [Run the Code Understanding workflow](#run-the-code-understanding-workflow)
    - [GUI walkthrough](#gui-walkthrough)
    - [CLI walkthrough](#cli-walkthrough)
  - [What you've accomplished](#what-youve-accomplished)
  - [Export and import knowledge graphs (Optional)](#export-and-import-knowledge-graphs-optional)
  - [Explore traces with MLflow (Optional)](#explore-traces-with-mlflow-optional)
  - [Delete](#delete)
- [Reference](#reference)
  - [How the workflow works](#how-the-workflow-works)
  - [Configuration variables](#configuration-variables)
  - [Add external analysis metadata](#add-external-analysis-metadata)
  - [Build container images](#build-container-images)
  - [Further reading](#further-reading)
- [Tags](#tags)

## Detailed description

Modernizing an unfamiliar application starts with understanding its structure.
Teams need to know which modules depend on one another, where important data
flows, and which changes could affect other parts of the system. This
quickstart analyzes a source repository and produces a knowledge graph and migration
report that teams can review before planning changes.

The Code Understanding workflow is the first phase of Agent Mesh for Software
Modernization. It prepares repository data, builds a knowledge graph with
GraphRAG, and uses it to generate a report and answer follow-up questions. The
separate Code Migration workflow is outside the scope of this repository.

### Who is this for?

- Application architects assessing a legacy system before modernization.
- Development teams taking ownership of an unfamiliar codebase.
- Platform and AI teams evaluating code analysis on Red Hat OpenShift AI.

You do not need to understand GraphRAG internals to follow the walkthrough.
You do need access to an OpenShift AI project and the model endpoints listed
below.

### Why code understanding matters for modernization

A legacy codebase contains deeply intertwined dependencies, hidden data flows, and architectural coupling that are difficult to uncover file-by-file. Migrating a component without that structural context introduces high regression risks and costly rework.

#### Why GraphRAG?

Standard vector search (RAG) finds code snippets based on keyword or semantic similarity, but it misses global relationships across hundreds of modules. **GraphRAG combines knowledge graphs with LLMs** to map the entire repository's architecture. This allows the workflow to:

- **Trace structural dependencies:** Map how functions, classes, and services connect across distinct files.
- **Understand global context:** Answer architectural questions (e.g., *"Which components depend on this legacy data store?"*) that vector search alone cannot resolve.
- **Identify logical migration boundaries:** Highlight tightly coupled modules that should be refactored together.

Treat the generated migration report and GraphRAG answers as evidence for planning: review findings against source code and organizational constraints before making production changes.

### What this quickstart provides

- OpenShift AI pipelines for data generation, GraphRAG indexing, and analysis.
- A Markdown migration report produced by the analysis pipeline.
- A web GUI for selecting repositories, starting runs, viewing reports, and
  asking questions.
- A prebuilt knowledge graph for the sample Tic-Tac-Toe repository, uploaded by
  the default MLflow-backed installation.
- Make targets for submitting pipelines and a command-line wrapper for queries.
- Helm and Make targets for installation, verification, and cleanup.

### What you'll do

In this quickstart, you will deploy the workflow and use the Code Understanding
GUI to query a prebuilt repository's knowledge graph and generate a migration
report from it. You will then build a new graph from the sample repository and
run a combined analysis across two repositories. The command-line walkthrough
covers the same steps.

You can repeat the process with one or more of your own repositories.

### Architecture diagrams

![Code Understanding workflow showing data generation, knowledge graph construction, and analysis](docs/images/code-understanding-architecture.jpg)

The architecture shows how Kubeflow pipeline components prepare source data,
build a knowledge graph with GraphRAG, and generate a migration report in
Red Hat OpenShift AI.

## Requirements

### Minimum hardware requirements

| Resource                            | Minimum or example                                                  | Used for                                          |
| ----------------------------------- | ------------------------------------------------------------------- | ------------------------------------------------- |
| CPU and memory                      | 8+ vCPUs and 24+ GiB RAM                                            | Quickstart workloads, separate from model serving |
| Persistent storage                  | Default `StorageClass` able to provision a 50 GiB ReadWriteOnce PVC | S4-backed S3-compatible object storage            |
| GPU for GraphRAG chat (optional)    | 1 NVIDIA H100 80 GB for `gpt-oss-120b`                               | GraphRAG chat model                               |
| GPU for embeddings (optional)       | 1 NVIDIA A10G for `e5-mistral-7b-instruct`                          | Embedding model                                   |
| GPU for the coding agent (optional) | 1 NVIDIA A10G for `Qwen3.5-9B-FP8` or 1 NVIDIA L40S for `Muse-Glimmer-30B-FP8`            | Tool-calling coding agent                         |

The GPUs are only required if you deploy the models on the quickstart cluster instead of using external endpoints. The quickstart can optionally deploy the embedding model and the tool-calling coding agent during installation. You can instead point any of the models at an existing OpenAI-compatible endpoint that your cluster can reach, configured in the provided `.env` file.

### Minimum software requirements

- Red Hat OpenShift 4.18+ (OpenShift 4.21+ for the optional UI add-ons).
- Red Hat OpenShift AI 3.4+.
- MLflow (the integration assumes OpenShift AI 3.4+). [Installation](https://docs.redhat.com/en/documentation/red_hat_openshift_ai_self-managed/3.4/html/working_with_mlflow/installing-mlflow_mlflow)
- OpenShift AI Pipelines. [Installation](https://docs.redhat.com/en/documentation/red_hat_openshift_ai_self-managed/3.5/html/openshift_ai_tutorial_-_fraud_detection_example/setting-up-a-project-and-storage#enabling-ai-pipelines)
- OpenShift CLI (`oc`). [Installation](https://docs.redhat.com/en/documentation/openshift_container_platform/4.22/html/cli_tools/openshift-cli-oc)
- Helm CLI (`helm`). [Installation](https://helm.sh/docs/intro/install/)
- Make (`make`). [Download and installation](https://www.gnu.org/software/make/)
- `jq` CLI (`jq`). [Download and installation](https://jqlang.org/download/)
- `uv` CLI (`uv`). [Installation](https://docs.astral.sh/uv/getting-started/installation/)
- **Optional:** Red Hat build of OpenTelemetry Operator. [Installation](https://docs.redhat.com/en/documentation/openshift_container_platform/4.18/html/distributed_tracing/distributed-tracing-otel-install)
- **Optional:** Tempo Operator. [Installation](https://docs.redhat.com/en/documentation/openshift_container_platform/4.18/html/distributed_tracing/distributed-tracing-tempo-install)

### Required user permissions

The installer needs permission to manage project resources, including workloads,
ImageStreams, service accounts, Roles, and RoleBindings, and to grant the chart's
`admin`, MLflow view/edit, and DSPA API access.

Cluster-scoped permissions are needed for these operations:

- **Namespace setup:** create the target namespace and apply its OpenShift AI
metadata. To skip this step, have an administrator prepare the namespace with
the `opendatahub.io/dashboard: "true"` label, then use
`make install MANAGE_NAMESPACE=false`.
- **Read access:** installation reads the cluster ingress configuration, and the
GUI reads the target Namespace object.
- **Optional telemetry:** read the OpenTelemetry and Tempo CRDs. Creating a
separate telemetry namespace also requires namespace management permissions.
- **Optional console plugin:** manage `ConsolePlugin` and `ConsoleLink` resources
and update the cluster console configuration.

Additional namespaced permissions are needed to read the gateway and its Route
in `openshift-ingress` and read console resources in `openshift-console` for the optional plugin.

An administrator or another authorized user must provision OpenShift AI,
MLflow, pipelines, and any optional operators before installation.

## Deploy

### 1. Clone the repository

```sh
git clone https://github.com/rh-ai-quickstart/agent-mesh-for-sw-modernization.git
cd agent-mesh-for-sw-modernization
```

Run the remaining commands from this directory. Log in to OpenShift using the
login command provided by your cluster's web console before installing.

### 2. Configure the environment

Copy the Make-compatible template and edit `.env`:

```sh
cp .env.template .env
```

Replace the template placeholders with real values. At the minimum, set:

- `KFP_NAMESPACE` to the target data science project.
- `AWS_SECRET_ACCESS_KEY` to a value of your choice. The installer uses it as
the secret key for the storage service.
- `GRAPHRAG_LLM_*` for the GraphRAG chat endpoint credentials. Use an existing endpoint or
[deploy on cluster](resources/models/deploying-gpt-oss-120b.md).
- `GIT_USERNAME` and `GIT_TOKEN` if the analyzed repository requires authentication.

For the embedding and coding agent models deployed during installation, remove or comment out the `EMBED_LLM_*` and `CODE_LLM_*` placeholders so the installer can set their defaults. To point them at existing endpoints instead, fill in the corresponding settings.

See [Configuration variables](#configuration-variables) for the environment
settings and common Make overrides.

### 3. Install on OpenShift AI

```bash
make install
```

This deploys the OpenShift AI pipeline server and S3-compatible storage,
uploads the workflow pipelines, and loads a sample knowledge graph into MLflow.

To also deploy the embedding model `e5-mistral-7b-instruct` and the coding agent `Qwen3.5-9B-FP8`, pass the optional flags:

```bash
make install DEPLOY_EMBEDDING_MODEL=true AGENT_MODEL=qwen
```

Set `AGENT_MODEL=muse-glimmer` to deploy Muse Glimmer 30B instead of Qwen3.5 9B.
Omit either flag if its endpoint is already configured in `.env`.

### Run the Code Understanding workflow

- [GUI walkthrough](#gui-walkthrough) to run pipelines, view reports, and query
  knowledge graphs in the Code Understanding GUI.
- [CLI walkthrough](#cli-walkthrough) to submit runs and query graphs from a
  terminal, then review reports in MLflow.

The prebuilt graph uses `intfloat/e5-mistral-7b-instruct` embeddings with
4,096 dimensions. Use a compatible embedding endpoint for the prebuilt graph
exercises. If you use a different embedding space or skipped the sample graph
upload, start with the full single-repository run.

<a name="gui-walkthrough"></a>
<details open>
<summary>GUI walkthrough</summary>

#### Deploy the GUI

Deploy the Code Understanding GUI after installing the workflow.

```sh
make deploy-console-app
```

Open the HTTPS URL printed by the command. If the namespace selector is
visible, choose the project you set in `KFP_NAMESPACE`.

Administrators can also deploy the OpenShift console plugin with
`make deploy-console-plugin` on OpenShift 4.21 or later. The target prints the
plugin URL, and the OpenShift application launcher lists **Code Understanding**.

#### 1. Query the prebuilt knowledge graph

1. Open **Runs** and find the `tic-tac-toe-sample` entry marked **Uploaded**.
2. Click the **Explore code** speech-bubble icon on that row to open the query
   panel.
3. Choose a sample query or type **What are the main modules in this
   repository?** and click **Send**. Look for the modules named in the answer
   and the graph sources it cites.

#### 2. Generate a migration report from the prebuilt graph

1. In **Runs**, select the uploaded `tic-tac-toe-sample` row and click
   **Re-run**.
2. In **Re-run Analysis**, confirm **Re-run report only** and click **Re-run**.
   The pipeline generates a migration report using the prebuilt graph.
3. Wait for the new `single_repo_<timestamp>` run to show **Succeeded**.
   Select the new run and click **View Report** to open it or **Download
   Report** to save the Markdown file.

![Runs with a completed analysis selected and report actions available](docs/images/console_runs.png)

In the report, review the identified components and dependencies and compare
the suggested migration order with the sample source code. If an evaluation
is available, open **Analysis Evaluation** to review it and open or download
its improvement plan.

![Migration report with a dependency graph and the Analysis Evaluation tab](docs/images/console_report.png)

#### 3. Run the full pipeline for one repository

1. In **Repositories**, click **Clear** and select only `tic-tac-toe-sample`
   on the `main` branch. Click **Analyze**.

   ![Repositories with the Tic-Tac-Toe sample selected](docs/images/console_repositories.png)

2. In **Confirm Run Analysis**, optionally expand **Special Outcomes** and
   describe what the report should cover. Click **Start Analysis** to prepare
   the source data, build a fresh knowledge graph, and generate a report.

   ![Confirm Run Analysis dialog for the selected repository](docs/images/console_start_analysis.png)

3. The GUI opens **Runs** so you can track progress. Building the graph
   takes time and depends on the repository size and available resources.
   Once the run shows **Succeeded**, select it and click **View Report**.
4. On that run's row, click **Explore code** and ask **Which components
   should we investigate first, and why?** The query uses the graph built by
   the selected run.

![Code knowledge graph query panel for a Tic-Tac-Toe run](docs/images/console_chat.png)

For a completed full run, **Re-run from scratch** rebuilds the graph and
generates a report. **Re-run report only** reuses that run's graph.

![Re-run Analysis dialog showing both modes for a completed full run](docs/images/console_rerun.png)

#### 4. Analyze and query multiple repositories

1. In **Repositories**, click **Clear** and select these two related Java
   repositories on the `main` branch. If either is missing, click **Add new
   repository**, paste its URL, and set **Branch** to `main`.

   - [North Pole Southern Train](https://github.com/kfrankli/northpolesouthern-train)
   - [North Pole Southern Timetable](https://github.com/kfrankli/northpolesouthern-timetable)

2. With both repositories selected, click **Analyze**. Confirm the two
   repositories and click **Start Analysis** to build a combined knowledge
   graph and generate a migration report.
3. In **Runs**, wait for the new **Combined repos** entry to show
   **Succeeded**. Select it and click **View Report** to review dependencies
   across the two applications.
4. Click **Explore code** on the combined run and ask **Which repositories
   share dependencies that affect migration order?**

#### 5. Analyze your own repositories

Add your repository URL and branch in **Repositories**.
Select one repository for a focused analysis or select several for a combined
analysis. For private repositories, set `GIT_USERNAME` and `GIT_TOKEN` in
`.env` and run `make apply-secrets` before starting the analysis.

</details>

<a name="cli-walkthrough"></a>
<details>
<summary>CLI walkthrough</summary>

Run these commands from the cloned repository after installation.

#### 1. Query the prebuilt graph and generate a report

Query the bundled Tic-Tac-Toe graph by its pipeline run ID. The wrapper prints
the answer when the query finishes.

```sh
wrappers/adhoc.sh "What are the main modules in this repository?" \
  --git-repo https://github.com/agapebondservant/tic-tac-toe-sample \
  --git-branch main \
  --pipeline-run-id 8e71296d-5458-4433-a7b5-48aea9caf346
```

Use the same graph to generate a migration report.

```sh
make run-pipelines ARGS="--single-repo --analysis-only" \
  PIPELINE_GIT_REPO=https://github.com/agapebondservant/tic-tac-toe-sample \
  PIPELINE_GIT_BRANCH=main \
  PIPELINE_RUN_ID=8e71296d-5458-4433-a7b5-48aea9caf346
```

#### 2. Track runs and read reports

1. In the OpenShift application launcher, open **Red Hat OpenShift AI**.
   In your project, go to **Develop & train > Pipelines > Runs**. Open the
   run you submitted and wait for **Complete**. Save the **Run ID** from
   the **Details** tab or from the command output.
2. In the application launcher, open **MLflow**, select your project
   workspace, and open the `<project>/code-refactoring/assets/results`
   experiment, where `<project>` is your `KFP_NAMESPACE`.
3. Under **Model training**, find the run with a `kfp_run_id` tag that
   matches your pipeline run ID. In its **Artifacts** tab, open the report under
   `results/pipelines/agapebondservant-tic-tac-toe-sample-main/` for the
   sample repository or `results/pipelines/multi-repo/` for a combined run.

#### 3. Run the full pipeline and query the new graph

```sh
make run-pipelines ARGS="--single-repo" \
  PIPELINE_GIT_REPO=https://github.com/agapebondservant/tic-tac-toe-sample \
  PIPELINE_GIT_BRANCH=main
```

For a custom report section, append
`ANALYSIS_GOAL="Plan a migration to Rust on OpenShift."` to the command.
Once the run completes, open its report in MLflow and replace
`<full-run-id>` with the ID of the run that built the new graph.

```sh
wrappers/adhoc.sh "Which components should we investigate first, and why?" \
  --git-repo https://github.com/agapebondservant/tic-tac-toe-sample \
  --git-branch main \
  --pipeline-run-id '<full-run-id>'
```

Omit `--pipeline-run-id` to query the latest graph for the repository and
branch. To generate another report from the same graph, use the analysis-only
command with that graph's run ID as `PIPELINE_RUN_ID`. Add `--enhanced` to a
query when it needs context beyond the graph, such as knowledge of a target
platform. Review these answers with extra care because the model can
introduce claims that the graph cannot verify.

#### 4. Submit a multi-repository run and query its graph

Use the checked-in [repo_list.json](workflows/examples/code_understanding/assets/repos/repo_list.json)
to analyze the North Pole Southern Train and Timetable repositories together.

```sh
make run-pipelines ARGS="--multi-repo" \
  PIPELINE_GIT_REPO_LIST=workflows/examples/code_understanding/assets/repos/repo_list.json
```

Once the run completes, open its combined report in MLflow. Omit the
repository flags to ask a question about the latest combined graph.

```sh
wrappers/adhoc.sh "Which repositories share dependencies that affect migration order?"
```

#### 5. Analyze your own repositories from the CLI

For a single-repository run, set `PIPELINE_GIT_REPO` and
`PIPELINE_GIT_BRANCH` when submitting the pipeline. For a combined run, point
`PIPELINE_GIT_REPO_LIST` to a local JSON file with one object per repository.

```json
[
  { "git_repo": "https://github.com/org/repo1", "git_branch": "main" },
  { "git_repo": "https://github.com/org/repo2", "git_branch": "main" }
]
```

For private repositories, set `GIT_USERNAME` and `GIT_TOKEN` in `.env` and
run `make apply-secrets` before submitting the pipeline.

</details>

### What you've accomplished

You deployed the Code Understanding workflow, generated and reviewed a
migration report, and asked questions grounded in a knowledge graph. You also
built a graph for a single repository and used a combined graph to explore
dependencies across repositories. You can use the same steps to investigate
your own codebase before planning a migration.

### Export and import knowledge graphs (Optional)

Administrators can export knowledge graphs from MLflow to restore them later
or move them between projects or clusters. Export any knowledge graphs you
want to keep before deleting the deployment.

The commands use the project configured by `KFP_NAMESPACE` in `.env`. To use
a different project, add `KFP_NAMESPACE=<project-name>` to the command.

First, list the available knowledge graphs and copy the pipeline run ID of the
one you want to export:

```sh
make list-knowledge-graphs
```

Example output:

```text
Knowledge graphs in agent-mesh-demo (1)

Repository / Knowledge graph              Type    Uploaded  Latest  Started (UTC)        Pipeline Run ID
----------------------------------------  ------  --------  ------  -------------------  ------------------------------------
agapebondservant-tic-tac-toe-sample-main  Single  yes       yes     2026-10-12 19:39:52  c7e47028-2df8-4a57-a045-9ed3605bcf17
```

Export the selected knowledge graph to a local archive. Replace
`<pipeline-id>` with the ID from the list. Set `EXPORT_PATH` to the local
`.tar.gz` path that export writes to and import reads from.

```sh
make export-knowledge-graphs PIPELINE_RUN_ID=<pipeline-id> \
  EXPORT_PATH=artifacts/indexes/my-knowledge-graph.tar.gz
```

You can also export the latest completed knowledge graph for a single
repository by its Git slug (owner, repository, and branch). If you omit
`EXPORT_PATH`, export saves the archive under `artifacts/indexes/` and prints
its path.

```sh
make export-knowledge-graphs GIT_SLUG=agapebondservant-tic-tac-toe-sample-main
```

Example output:

```text
Knowledge graph: agapebondservant-tic-tac-toe-sample-main
Type: Single repository
Pipeline Run ID: c7e47028-2df8-4a57-a045-9ed3605bcf17
Namespace: agent-mesh-demo

Knowledge graph saved to "artifacts/indexes/agapebondservant-tic-tac-toe-sample-main-c7e47028-2df8-4a57-a045-9ed3605bcf17.tar.gz"
```

Export looks up pipeline IDs in the selected project's MLflow experiment. If
multiple active, completed runs share a pipeline ID, export selects the newest
by start time and prints the number of matches.

Finally, import the archive into the destination project's MLflow instance:

```sh
make import-knowledge-graphs KFP_NAMESPACE=destination-project \
  EXPORT_PATH=artifacts/indexes/my-knowledge-graph.tar.gz
```

Import creates a new MLflow run and reports the original pipeline run ID.
Importing the same archive again reuses the previously imported knowledge
graph unless you set `FORCE_IMPORT=true`.

To run analysis in the destination project, use the source repository URL
and branch along with the pipeline ID reported by the import.

```sh
make run-pipelines KFP_NAMESPACE=destination-project ARGS="--single-repo --analysis-only" \
  PIPELINE_GIT_REPO='<repository-url>' \
  PIPELINE_GIT_BRANCH='<branch>' \
  PIPELINE_RUN_ID='<pipeline-id>'
```

### Explore traces with MLflow (Optional)

The application uses MLflow tracing to record LLM requests. These traces are
logged to the `AIP-default` experiment and are available in MLflow without
deploying OpenTelemetry or Tempo. In MLflow, select your project, choose
**Experiments > AIP-default**, then select **Traces** in the left panel.
![MLflow traces view](docs/images/traces.png)

To also send traces to Tempo, install the Red Hat build of the OpenTelemetry
Operator and Tempo Operator listed under
[Minimum software requirements](#minimum-software-requirements), then enable
the optional OpenTelemetry and Tempo deployment:

```sh
make install DEPLOY_OTEL=true
```

This flag deploys an OpenTelemetry Collector and Tempo and enables dual export,
so traces are sent to both MLflow and Tempo. The Tempo copy can be queried
using your cluster's tracing tools.

### Delete

When you have finished, run:

```sh
make uninstall
```

This removes the application Helm releases, pipeline and query jobs,
associated pipeline workflows, project workbench ImageStreams, application
secrets, and PVC-backed application data. The application and telemetry
namespaces remain. Externally stored MLflow data, externally pushed container
images, and the optional cluster-wide OpenShift console plugin also remain.

To clean up MLflow data separately:

```sh
make clean-mlflow ARGS=--dry-run
make clean-mlflow
```

Stop active pipelines and queries first (or run `make uninstall`) to prevent
them from writing more data during cleanup.

MLflow experiment deletion is a **soft delete**. Stored artifact files are
not permanently removed by this target. To reclaim storage, an MLflow
administrator must run [server-side garbage collection](https://mlflow.org/docs/latest/api_reference/cli.html#mlflow-gc)
against the server's backend and artifact store, scoped to the experiment IDs
printed by the command.

## Reference

### How the workflow works

1. **Data generation** collects relevant files from the chosen repository,

   converts them to text, and adds metadata.
2. **Knowledge graph construction** uses GraphRAG to build a knowledge graph from the prepared code.
3. **Data analysis** queries the knowledge graph and writes a Markdown migration report.

   Ad hoc queries use the same knowledge graph for further investigation.

During data generation, the coding agent runs enrichment skills. These skills
add findings such as RHEL 10 compatibility issues to the metadata GraphRAG uses
to build the knowledge graph. They can also prepare a custom migration report section when you set
`ANALYSIS_GOAL` on a full single-repository run, or generate language mappings
when no supported languages are detected and `ALLOW_DYNAMIC_LANGUAGE_SUPPORT=true`
is set.

### Configuration variables

Copy [.env.template](.env.template) to configure persistent settings. Make
command-line assignments override values in `.env`, which take precedence
over inherited environment values and Makefile defaults.

| Variables                                                                                                                              | Purpose                                                          |
| -------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_S3_BUCKET`                                                                          | S4 credentials and application data bucket                       |
| `GIT_USERNAME`, `GIT_TOKEN`                                                                                                            | Credentials for private Git repositories                         |
| `GIT_REPO`, `GIT_BRANCH`, `GIT_REPO_LIST`                                                                                              | Single-repository source and multi-repository JSON list          |
| `GRAPHRAG_LLM_TOKEN`, `GRAPHRAG_LLM_ID`, `GRAPHRAG_LLM_API_BASE`, `GRAPHRAG_LLM_PROVIDER`, `GRAPHRAG_LLM_PROVIDER_SETTINGS_XML`        | Chat model credentials, endpoint, and GraphRAG provider settings |
| `EMBED_LLM_TOKEN`, `EMBED_LLM_ID`, `EMBED_LLM_API_BASE`, `EMBED_LLM_PROVIDER`, `EMBED_LLM_PROVIDER_SETTINGS_XML`                       | Embedding model credentials, endpoint, and provider settings     |
| `GROUND_TRUTH_LLM_TOKEN`, `GROUND_TRUTH_LLM_ID`, `GROUND_TRUTH_LLM_API_BASE`, `GROUND_TRUTH_LLM_PROVIDER`, `GROUND_TRUTH_LLM_THINKING` | Optional ground-truth evaluation model                           |
| `JUDGE_LLM_TOKEN`, `JUDGE_LLM_ID`, `JUDGE_LLM_API_BASE`, `JUDGE_LLM_PROVIDER`, `JUDGE_LLM_THINKING`                                    | Optional judge evaluation model                                  |
| `CODE_LLM_TOKEN`, `CODE_LLM_ID`, `CODE_LLM_API_BASE`, `CODE_LLM_PROVIDER`                                                              | Tool-calling model for data-generation enrichment skills         |
| `GRAPHRAG_LOCAL_QUERY_SKIP_TLS_VERIFY`                                                                                                   | TLS certificate verification setting for local GraphRAG queries |
| `ALLOW_DYNAMIC_LANGUAGE_SUPPORT`                                                                                                       | Enable fallback language detection during data generation        |
| `KFP_NAMESPACE`, `KFP_DATA_GENERATION_OUTPUT_PATH`, `KFP_DATA_INDEXING_OUTPUT_PATH`                                                    | Target project and pipeline data paths                           |
| `KFP_IMAGE_REGISTRY`                                                                                                                   | Registry for workflow, GUI, and plugin images                    |
| `KFP_DATA_GENERATION_BASE_IMAGE_NAME`, `KFP_INDEXING_BASE_IMAGE_NAME`, `KFP_ANALYSIS_BASE_IMAGE_NAME`, `KFP_PIPELINE_TOOLS_IMAGE_NAME` | Pipeline image names                                             |
| `KFP_DATA_GENERATION_BASE_IMAGE_TAG`, `KFP_INDEXING_BASE_IMAGE_TAG`, `KFP_ANALYSIS_BASE_IMAGE_TAG`, `KFP_PIPELINE_TOOLS_IMAGE_TAG`     | Optional image tags; default to `BASE_VERSION`                   |
| `CONSOLE_APP_IMAGE_NAME`, `CONSOLE_PLUGIN_IMAGE_NAME`, `CONSOLE_IMAGE_TAG`                                                             | Optional GUI and plugin image names and tag                      |
| `CONSOLE_ROUTE_HOST`                                                                                                                   | Optional fully qualified Route host for the standalone GUI        |
| `RHOAI_MCP_ENABLED`, `RHOAI_MCP_IMAGE`                                                                                                  | Enable the optional OpenShift AI MCP server and select its image |
| `MLFLOW_TRACKING_URI`, `MLFLOW_TRACKING_INSECURE_TLS`, `MLFLOW_TRACKING_AUTH`                                                          | MLflow endpoint, TLS setting, and authentication mode            |
| `RHOAI_MLFLOW_COST_MONITORING_ENABLED`                                                                                                  | Include model costs in MLflow logging when available            |
| `ASSET_LOADER`, `INSTALL_PREBUILT_INDEX`, `CUSTOM_EVALUATOR`                                                                           | Asset backend, sample knowledge graph upload, and evaluator      |
| `LOGLEVEL`                                                                                                                             | Application logging level                                        |
| `OTEL_SERVICE_NAME`, `OTEL_NAMESPACE`, `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER`                                                  | Optional tracing resources and exporter                          |
| `MLFLOW_TRACE_ENABLE_OTLP_DUAL_EXPORT`                                                                                                 | Also export MLflow traces to OpenTelemetry. The Makefile default follows `DEPLOY_OTEL`. |
| `OTEL_SEMCONV_STABILITY_OPT_IN`                                                                                                        | OpenTelemetry semantic-convention setting                        |

Use `ANALYSIS_GOAL` to request a custom report section in a full
single-repository run. Use `PIPELINE_RUN_ID` to select a knowledge graph for
analysis-only runs or exports, and `--pipeline-run-id` for ad hoc queries.
Run `make help-all` for other Make overrides.

### Add external analysis metadata

To enrich an analyzed repository with data from a vulnerability scanner,
dependency analyzer, or other tool, put its JSON output in a `.code_metadata`
directory at that repository's root. The data-generation stage merges those
files into its dataset before building the knowledge graph. Each file must follow the
`[code_metadata_schema.json](workflows/examples/code_understanding/assets/schemas/code_metadata_schema.json)`
schema; fields that do not apply to a tool can be omitted.

### Build container images

Published images are used by default. If you change the application and need
your own images, set `KFP_IMAGE_REGISTRY` in `.env`, authenticate to that
registry, and build and push the images with Podman:

```sh
make build-images VERSION=dev
```

The target builds and pushes all workflow, GUI, and plugin images. Set the matching
image tags in `.env` before deploying those images. Set
`CONTAINER_ENGINE=docker` to use Docker Buildx instead.

### Further reading

- [Red Hat OpenShift AI documentation](https://docs.redhat.com/en/documentation/red_hat_openshift_ai_self-managed/)
- [GraphRAG documentation](https://microsoft.github.io/graphrag/)
- [Kubeflow Pipelines documentation](https://www.kubeflow.org/docs/components/pipelines/)
- [MLflow documentation](https://mlflow.org/docs/latest/)

## Tags

- **Title:** Agent Mesh for Software Engineering - Code Understanding
- **Description:** Analyze legacy code with GraphRAG and generate an evidence-based modernization plan on Red Hat OpenShift AI.
- **Industry:** Cross-industry
- **Product:** Red Hat OpenShift AI
- **Use case:** Application modernization, code understanding, generative AI
- **Contributor organization:** Red Hat

