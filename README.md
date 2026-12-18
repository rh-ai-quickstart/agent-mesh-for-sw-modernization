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
  - [4. GUI Walkthrough](#4-gui-walkthrough)
    - [4.1 Deploy the GUI](#41-deploy-the-gui)
    - [4.2 Ask a question using the prebuilt knowledge graph](#42-ask-a-question-using-the-prebuilt-knowledge-graph)
    - [4.3 Generate a migration report using the prebuilt knowledge graph](#43-generate-a-migration-report-using-the-prebuilt-knowledge-graph)
    - [4.4 Run your first full code analysis](#44-run-your-first-full-code-analysis)
    - [4.5 Analyze multiple repositories](#45-analyze-multiple-repositories)
    - [4.6 Analyze your own repositories](#46-analyze-your-own-repositories)
  - [5. CLI Walkthrough](#5-cli-walkthrough)
    - [5.1 Ask a question using the prebuilt knowledge graph](#51-ask-a-question-using-the-prebuilt-knowledge-graph)
    - [5.2 Generate a migration report using the prebuilt knowledge graph](#52-generate-a-migration-report-using-the-prebuilt-knowledge-graph)
    - [5.3 Run your first full code analysis](#53-run-your-first-full-code-analysis)
    - [5.4 Analyze multiple repositories](#54-analyze-multiple-repositories)
    - [5.5 Analyze your own repositories](#55-analyze-your-own-repositories)
  - [6. What you've accomplished](#6-what-youve-accomplished)
  - [7. Export and import knowledge graphs (Optional)](#7-export-and-import-knowledge-graphs-optional)
  - [8. Explore traces with MLflow (Optional)](#8-explore-traces-with-mlflow-optional)
  - [9. View evaluation reports (Optional)](#9-view-evaluation-reports-optional)
  - [10. Delete](#10-delete)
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
- Teams planning on-premises modernization who want the flexibility to use locally hosted or cloud-hosted models.

You do not need to understand GraphRAG internals to follow the walkthrough.
You do need access to an OpenShift AI project and the model endpoints listed
below.

### Why code understanding matters for modernization

A legacy codebase contains deeply intertwined dependencies, hidden data flows, and architectural coupling that are difficult to uncover file-by-file. Migrating a component without that structural context introduces high regression risks and costly rework.

#### Why GraphRAG?

Standard vector search RAG finds code snippets based on keyword or semantic similarity, but it misses global relationships across hundreds of modules. **GraphRAG combines knowledge graphs with LLMs** to map the entire repository's architecture. This allows the workflow to:

- **Trace structural dependencies:** Map how functions, classes, and services connect across distinct files.
- **Understand global context:** Answer architectural questions (e.g., *"Which components depend on this legacy data store?"*) that vector search alone cannot resolve.
- **Identify logical migration boundaries:** Highlight tightly coupled modules that should be refactored together.

#### Why SDGHub?

Vanilla GraphRAG addresses gaps with global context, but it was originally designed for natural language prose, not raw source code. Without augmentation, 
standard GraphRAG does a poor job of understanding the structure of a codebase like it needs to.

**[SDGHub](https://github.com/Red-Hat-AI-Innovation-Team/sdg_hub)** - a modular, synthetic data generation framework from Red Hat - is used to generate structured metadata annotations for the GraphRAG 
indexer by running LLM-powered **flows** over every source and configuration file in the codebase. 
The metadata - imports, libraries, methods, packages etc - is prepended to each file before GraphRAG indexes it, converting the raw source code into annotated text files. 
This is a format that GraphRAG handles well, and it produces more accurate results.

### What this quickstart provides

- OpenShift AI pipelines for synthetic data generation with SDGHub, GraphRAG indexing, and analysis.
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

| Resource                            | Recommended minimum                                                            | Used for                                          |
| ----------------------------------- |--------------------------------------------------------------------------------| ------------------------------------------------- |
| CPU and memory                      | 8+ vCPUs and 24+ GiB RAM                                                       | Quickstart workloads, separate from model serving |
| Persistent storage                  | Default `StorageClass` able to provision a 50 GiB ReadWriteOnce PVC            | S3-compatible object storage            |
| GPU for GraphRAG chat (optional)    | 1 NVIDIA H100 80 GB for `gpt-oss-120b`                                         | GraphRAG chat model                               |
| GPU for embeddings (optional)       | 1 NVIDIA A10G for `e5-mistral-7b-instruct`                                     | Embedding model                                   |
| GPU for the coding agent (optional) | 1 NVIDIA A10G for `Qwen3.5-9B-FP8` or 1 NVIDIA L40S for `Muse-Glimmer-30B-FP8` | Tool-calling coding agent                         |

The GPUs are only required if you deploy the models on the quickstart cluster instead of using external endpoints. You can instead point any of the models at an existing OpenAI-compatible endpoint that your cluster can reach, configured in the provided `.env` file.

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

The installer requires [admin permissions](https://docs.redhat.com/en/documentation/openshift_container_platform/4.18/html/rbac/using-rbac#default-roles_using-rbac) on the target namespace for the bulk of the installation. 
In addition, the following aspects of the installation require cluster-scoped permissions:

- **Namespace setup:**
  - `create` on `Namespace` and `update` to apply the `opendatahub.io/dashboard: "true"` and `policy-group.network.openshift.io/ingress: ""` labels
  - (Optionally, have an administrator prepare the namespace with these labels, then use `make install MANAGE_NAMESPACE=false`.)
- **Read access:**
  - `get` on the cluster `ingress.config` resource (to discover the apps domain)
  - `list` / `get` on `Namespace` objects (for the GUI namespace selector)
- **Optional telemetry:**
  - `create` / `update` / `delete` on `OpenTelemetryCollector` and `TempoStack` custom resources (the OpenTelemetry and Tempo operators must already be installed)
  - `create` on `Namespace` if deploying to a separate telemetry namespace
- **Optional console plugin:**
  - `create` / `update` / `delete` on the cluster-scoped `ConsolePlugin` and `ConsoleLink` resources

## Deploy

### 1. Clone the repository

```sh
git clone https://github.com/rh-ai-quickstart/agent-mesh-for-sw-modernization.git
cd agent-mesh-for-sw-modernization
```

Log in to OpenShift using the login command provided by your cluster's web console before installing.

### 2. Configure the environment

Copy the Make-compatible template and edit `.env`:

```sh
cp .env.template .env
```

Replace the template placeholders with real values. At a minimum, set:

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

To install the Code Understanding workflow, run the following command:
```bash
make install
```

To deploy the embedding model `e5-mistral-7b-instruct` and the coding agent model `Muse Glimmer 30B` on-premises, pass the optional flags:

```bash
make install DEPLOY_EMBEDDING_MODEL=true AGENT_MODEL=muse-glimmer
```

To deploy Qwen3.5 9B instead of Muse Glimmer 30B, set `AGENT_MODEL=qwen`.
Omit either flag if its endpoint is already configured in `.env`.

> The deployed embedding model works with the prebuilt knowledge graph.
> If you use another model, its embeddings must match the
> `intfloat/e5-mistral-7b-instruct` embedding space and have 4,096 dimensions.
> Otherwise, run the full single-repository pipeline to build a new knowledge
> graph with your embedding model.

After installation, follow the [GUI walkthrough](#4-gui-walkthrough) or the
[CLI walkthrough](#5-cli-walkthrough) to run the Code Understanding workflow.

### 4. GUI Walkthrough

<details open>
<summary>GUI steps</summary>

#### 4.1 Deploy the GUI

The standalone Code Understanding GUI offers a visual alternative to the default CLI workflow. Deploy it with the following command:

```sh
make deploy-console-app
```

Open the HTTPS route printed by the command.

> An OpenShift console plugin is also available for administrators. It requires
> OpenShift 4.21 or later and cluster-wide console permissions. The
> `make deploy-console-plugin` target deploys and enables the plugin, then
> prints its URL.

![Repositories page showing the Tic-Tac-Toe sample marked as analyzed and uploaded](docs/images/console_repositories.png)

In **Repositories**, you can add or select repositories and start an analysis. In
**Runs**, you can track progress, view or download reports, and ask questions about
the code using its knowledge graph.

You should be able to see `tic-tac-toe-sample` in the repository list, along with two other sample repositories. The installer uploads a prebuilt knowledge graph for [this simple Python game](https://github.com/agapebondservant/tic-tac-toe-sample), so you can query the code and generate a migration report right away.

#### 4.2 Ask a question using the prebuilt knowledge graph

In **Runs**, find the `tic-tac-toe-sample` entry with the **uploaded** tag.
Select the chat on the right and try a sample query. It can take a couple of minutes to generate a response.

![Question and answer from the prebuilt Tic-Tac-Toe knowledge graph](docs/images/console_prebuilt_query.png)

#### 4.3 Generate a migration report using the prebuilt knowledge graph

In **Runs**, select the uploaded `tic-tac-toe-sample` entry again and use **Re-run** to start an analysis-only pipeline from the prebuilt graph.

![Analysis-only Tic-Tac-Toe run in progress on the Runs page](docs/images/console_prebuilt_analysis_running.png)

Click **Refresh** in the upper right or reload the page, then reopen **Runs**
to see the latest status. Report generation time depends on the speed of your
model, but this should take ~10 minutes.

Once the run completes, select it and click **View Report** to open the report
or **Download Report** to save the Markdown file.

![Tic-Tac-Toe migration report with its dependency graph](docs/images/console_prebuilt_report.png)

In the report, review the identified components and dependencies and compare
the suggested migration order with the sample source code.

#### 4.4 Run your first full code analysis

In **Repositories**, select the example entry `tic-tac-toe-sample` and click **Analyze**.

In the dialog box, you can expand **Special Outcomes** to describe
what the report should cover. Click **Start Analysis** to prepare the source
data, build a fresh knowledge graph, and generate a report.

![Confirm Run Analysis dialog for the selected repository](docs/images/console_start_analysis.png)

The GUI opens **Runs** so you can track the analysis. Run time depends on the
repository size and available resources. For this sample repository and model service with a moderate speed it takes ~20 minutes.

When the run shows **Succeeded**, select it and click **View Report** to open a
migration report like the one in step 4.3. Use the chat icon on the run's row
to ask questions using the new knowledge graph.

![Code knowledge graph query panel for a Tic-Tac-Toe run](docs/images/console_chat.png)

For a completed full run, **Re-run from scratch** rebuilds the graph and
generates a report. **Re-run report only** reuses that run's graph.

![Re-run Analysis dialog showing both modes for a completed full run](docs/images/console_rerun.png)

#### 4.5 Analyze multiple repositories

Combined analysis builds one knowledge graph and a migration report across multiple repositories so you can see which dependencies affect migration order.
The examples pair a Java train library with a timetable application that
depends on it.

In **Repositories**, click **Clear** and select these two Java repositories.
Both are included in the default repository list.

- [North Pole Southern Train](https://github.com/kfrankli/northpolesouthern-train)
- [North Pole Southern Timetable](https://github.com/kfrankli/northpolesouthern-timetable)

With both repositories selected, click **Analyze** and then **Start Analysis**.

![Confirm Run Analysis dialog with both sample repositories selected](docs/images/console_multi_repo_start_analysis.png)

In **Runs**, wait for the new **Combined repos** entry to show **Succeeded** (~20 min).
Select it and click **View Report** to open the combined migration report.
The report highlights dependencies between the two applications that can help
you decide which to migrate first.

![Combined migration report showing the timetable repository's dependency on the train repository](docs/images/console_multi_repo_report.png)

Use the chat icon on the run's row to ask questions using the new knowledge
graph.

![Combined knowledge graph query showing shared dependencies and migration order](docs/images/console_multi_repo_query.png)

#### 4.6 Analyze your own repositories

To run an analysis on your own repositories, open **Repositories** and use
**Add new repository** to enter the URL and branch for each repository.

![Add Repository dialog with fields for the repository URL and branch](docs/images/console_add_repository.png)

Select one repository for a focused analysis or select several for a combined
analysis. For private repositories, set `GIT_USERNAME` and `GIT_TOKEN` in
`.env` and run `make apply-secrets` before starting the analysis.

</details>

### 5. CLI Walkthrough

<details>
<summary>CLI steps</summary>

<br>

Run these commands from the cloned repository after installation.

#### 5.1 Ask a question using the prebuilt knowledge graph

You can query the prebuilt Tic-Tac-Toe knowledge graph before running a pipeline. It will take a couple of minutes to generate a response.

```sh
wrappers/adhoc.sh \
    "What are the main modules in this repository?" \
    --git-repo https://github.com/agapebondservant/tic-tac-toe-sample \
    --git-branch main \
    --pipeline-run-id 8e71296d-5458-4433-a7b5-48aea9caf346
```

**Example output**

```
##################ADHOC RESULTS##################

Main Modules in the Tic‑Tac‑Toe Repository

Repository URL
The source code lives in a single GitHub repository: https://github.com/agapebondservant/tic-tac-toe-sample [Data: Sources (0)]

Package Overview
The repository provides a single Python package named **game** (referred to as the GAME package) that implements a complete command‑line Tic‑Tac‑Toe application. The package groups all core functions needed to run the game, making it a self‑contained module that can be executed directly [Data: Entities (1); Relationships (8, 9, 10, 11, 12, 13)]

Core Functions (Modules)

1. **PLAY** – The central orchestrator that runs the game loop...
```

#### 5.2 Generate a migration report using the prebuilt knowledge graph

This command generates a migration report by reusing the prebuilt Tic-Tac-Toe
knowledge graph.

```sh
make run-pipelines ARGS="--single-repo --analysis-only" \
  PIPELINE_RUN_ID=8e71296d-5458-4433-a7b5-48aea9caf346 \
  PIPELINE_GIT_REPO=https://github.com/agapebondservant/tic-tac-toe-sample \
  PIPELINE_GIT_BRANCH=main
```

In the OpenShift web console, open the application launcher. Under
**OpenShift Self Managed Services**, select **Red Hat OpenShift AI**.

![OpenShift web console application launcher showing MLflow and Red Hat OpenShift AI](docs/images/openshift_application_launcher.png)

In your OpenShift AI project, go to **Develop & train > Pipelines > Runs**.
Open the new `single_repo_<timestamp>` run and wait for its status to show
**Complete**. Generating the report can take about 10 minutes, depending on the
speed of your model. Copy the new run's **Run ID** from the **Details** tab.

![Graph tab of the analysis-only run in OpenShift AI](docs/images/analysis_only_pipeline.png)

<a name="view-migration-report-in-mlflow"></a>

In the OpenShift web console, open the application launcher and select **MLflow**.
Select your project workspace and open the `<project>/code-refactoring/assets/results`
experiment, where `<project>` is your `KFP_NAMESPACE`.

Under **Model training**, use the **Columns** dropdown to show `pipeline_run_id` and `category`.
Find the entry whose `pipeline_run_id` matches the completed pipeline's **Run ID**
and whose `category` is `analysis`. Open its **Artifacts** tab and select the
Markdown migration report under `results/pipelines/`. For the Tic-Tac-Toe example,
the report is in `results/pipelines/agapebondservant-tic-tac-toe-sample-main/`.

![Analysis only MLflow report](docs/images/analysis_only_mlflow_report.png)

Look for the components and dependencies the report identifies, then compare
its suggested migration order with the sample source code. You can also download
the report using the download icon at the top right of the report.

The report gives you a starting point for planning and discussion.

#### 5.3 Run your first full code analysis

To analyze the sample Tic-Tac-Toe repository from scratch, submit its
single-repository pipeline. This run generates data and builds a new knowledge graph
before producing the migration report.

```sh
make run-pipelines ARGS="--single-repo" \
  PIPELINE_GIT_REPO=https://github.com/agapebondservant/tic-tac-toe-sample \
  PIPELINE_GIT_BRANCH=main
```

Optionally, for single-repository pipelines, you can include the `ANALYSIS_GOAL`
setting to indicate a specific goal that the analysis should focus on.

```sh
make run-pipelines ARGS="--single-repo" \
  PIPELINE_GIT_REPO=https://github.com/agapebondservant/tic-tac-toe-sample \
  PIPELINE_GIT_BRANCH=main \
  ANALYSIS_GOAL="Migrate this repository to a modern Rust application deployed on OpenShift."
```

In OpenShift AI, go to **Develop & train > Pipelines > Runs**, open the new
`single_repo_<timestamp>` run, and wait for it to succeed. Allow about 20 minutes
for the sample Tic-Tac-Toe run to build the graph and generate the report. The
actual time depends on repository size, model speed, and available resources.

![OpenShift AI single repo pipeline](docs/images/single_repo_pipeline.png)

To generate another report from this knowledge graph later, set `PIPELINE_RUN_ID` in the
[analysis-only command](#52-generate-a-migration-report-using-the-prebuilt-knowledge-graph)
to **Run ID** shown on the
completed run's **Details** tab.

![Details tab of a completed OpenShift AI single-repository run showing the Run ID](docs/images/single_repo_run_details.png)

The run ID is also printed at the end of `make run-pipelines`:

```
✅ Submitted: SUCCESS
==> Pipeline run ID: <the pipeline-run-id>
```

Follow the [MLflow steps](#view-migration-report-in-mlflow) to open
the Markdown migration report. If the run fails, inspect the failed pipeline
task before moving to the query step.

![Single-repo MLflow report](docs/images/single_repo_mlflow_report.png)

Query the latest knowledge graph for the sample repository and branch.

```sh
wrappers/adhoc.sh \
  "Which components should we investigate first, and why?" \
  --git-repo https://github.com/agapebondservant/tic-tac-toe-sample \
  --git-branch main
```

To query a specific knowledge graph, add `--pipeline-run-id '<full-run-id>'` using the
ID of the full pipeline run that built it.

The wrapper submits a query job and prints its answer when the job completes.

**Example output**

```
##################ADHOC RESULTS##################

Investigation Priorities and Rationale

The Tic‑Tac‑Toe codebase is organized as a single GAME package that contains all of the functional components needed to run the game.  Because the package is tightly coupled, the most effective way to understand and assess the system is to start with the components that have the highest centrality and the greatest impact on overall behavior.

1. **PLAY (the orchestrator)** – PLAY is the entry point and drives the entire game loop.  It initializes the board, alternates turns, calls the move‑generation routines, updates the display, and checks for win or draw conditions.  It also...
```

If the response indicates that the knowledge graph did not contain enough
information to answer a query, you can run an **enhanced query**. Pass
`--enhanced` to supplement the knowledge graph's data with the LLM's internal knowledge.

```sh
./wrappers/adhoc.sh \
  "What are the common security vulnerabilities in Python applications like this one?" \
  --git-repo https://github.com/agapebondservant/tic-tac-toe-sample \
  --git-branch main \
  --enhanced
```

Because of the nature of LLM generation tasks, enhanced queries carry a higher
risk of hallucination than purely graph-grounded answers. This approach should only
be used when the question's scope goes beyond what the knowledge graph captures
— for example, asking about industry best practices, comparing the codebase to
external frameworks, or requesting migration guidance that depends on knowledge
of target platforms.

#### 5.4 Analyze multiple repositories

You can run the same pipeline on multiple repositories to build a combined
knowledge graph and compare dependencies that may affect migration order.

This example pairs [North Pole Southern Train](https://github.com/kfrankli/northpolesouthern-train),
a Java train library, with [North Pole Southern Timetable](https://github.com/kfrankli/northpolesouthern-timetable),
a timetable application that depends on it.

From the quickstart directory, submit the multi-repository pipeline using
the checked-in [train-repos.json](workflows/examples/code_understanding/assets/repos/train-repos.json).

```sh
make run-pipelines ARGS="--multi-repo" \
  PIPELINE_GIT_REPO_LIST=workflows/examples/code_understanding/assets/repos/train-repos.json
```

In OpenShift AI, open the new run under **Develop & train > Pipelines > Runs**. Once the run succeeds (~20 min),
copy its **Run ID** from the **Details** tab and follow the
[MLflow steps](#view-migration-report-in-mlflow) to review the combined report
under `results/pipelines/multi-repo/`.

![Multi-repo migration report](docs/images/multi_repo_mlflow_report.png)

To ask a question across the combined knowledge graph, omit the repository flags.

```sh
wrappers/adhoc.sh "Which repositories share dependencies that affect migration order?"
```

**Example output**

```
##################ADHOC RESULTS##################

**Shared Dependencies and Migration Order**

**Repositories and URLs**
- **northpolesouthern‑train** – https://github.com/kfrankli/northpolesouthern-train
- **northpolesouthern‑timetable** – https://github.com/kfrankli/northpolesouthern-timetable

**Dependency that determines migration order**
- The timetable code (`TIMETABLEAPP`) invokes `TRAINCATALOG.getTrains()`. This method constructs `Train` objects from the `Train` class defined in the **northpolesouthern‑train** repository. Consequently, the timetable repository has a hard‑coded compile‑time and runtime dependency on the train repository.
- **Migration sequence:** the **northpolesouthern‑train** repository must be built or migrated before the **northpolesouthern‑timetable** repository can be compiled or executed...
```

#### 5.5 Analyze your own repositories

For a single-repository analysis, set `GIT_REPO` and `GIT_BRANCH` in `.env` to
your repository URL and branch. If a repository is private, set `GIT_USERNAME`
and `GIT_TOKEN` in `.env` and apply the updated settings before submitting the
run.

```sh
make apply-secrets
make run-pipelines ARGS="--single-repo"
```

For a multi-repository analysis, save your URLs and branches in a JSON file
using the [same format as the train example](#54-analyze-multiple-repositories).

```sh
make run-pipelines ARGS="--multi-repo" PIPELINE_GIT_REPO_LIST=./my-repos.json
```

Run time depends on the size and number of repositories, model speed, and
available resources. After the run succeeds, review its Markdown migration
report and query the resulting knowledge graph.

</details>

### 6. What you've accomplished

You deployed the Code Understanding workflow, generated and reviewed a
migration report, and asked questions grounded in a knowledge graph. You also
built a graph for a single repository and used a combined graph to explore
dependencies across repositories. You can use the same steps to investigate
your own codebase before planning a migration.

### 7. Export and import knowledge graphs (Optional)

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
make export-knowledge-graphs PIPELINE_RUN_ID='<pipeline-id>' \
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

### 8. Explore traces with MLflow (Optional)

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

### 9. View evaluation reports (Optional)

After a completed run, you may open it in the GUI and select the **Analysis Evaluation** tab to view and download an evaluation scorecard for the generated migration report. The evaluation uses rubric-based scoring to compare the run's output against a ground-truth baseline, returning a pairwise tabulation of results across each dimension.

Note that the GROUND_TRUTH_* and JUDGE_* environment variables must be set to configure the **ground truth** and **judge** models respectively. 
The **ground truth** model is used to generate the baseline for comparison, and the **judge** model is used to generate rubric scores for both the workflow and the ground truth baseline.
See [Configuration variables](#configuration-variables) for details.

### 10. Delete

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

1. **Data generation** collects relevant files from the chosen repository, converts them to text, and adds metadata.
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

| Variables                                                                                                                              | Purpose                                                                                                                   |
| -------------------------------------------------------------------------------------------------------------------------------------- |---------------------------------------------------------------------------------------------------------------------------|
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_S3_BUCKET`                                                                          | S3-compatible credentials and application data bucket                                                                     |
| `GIT_USERNAME`, `GIT_TOKEN`                                                                                                            | Credentials for private Git repositories                                                                                  |
| `GIT_REPO`, `GIT_BRANCH`, `GIT_REPO_LIST`                                                                                              | Single-repository source and multi-repository JSON list                                                                   |
| `GRAPHRAG_LLM_TOKEN`, `GRAPHRAG_LLM_ID`, `GRAPHRAG_LLM_API_BASE`, `GRAPHRAG_LLM_PROVIDER`, `GRAPHRAG_LLM_PROVIDER_SETTINGS_XML`        | Chat model credentials, endpoint, and GraphRAG provider settings                                                          |
| `EMBED_LLM_TOKEN`, `EMBED_LLM_ID`, `EMBED_LLM_API_BASE`, `EMBED_LLM_PROVIDER`, `EMBED_LLM_PROVIDER_SETTINGS_XML`                       | Embedding model credentials, endpoint, and provider settings                                                              |
| `GROUND_TRUTH_LLM_TOKEN`, `GROUND_TRUTH_LLM_ID`, `GROUND_TRUTH_LLM_API_BASE`, `GROUND_TRUTH_LLM_PROVIDER`, `GROUND_TRUTH_LLM_THINKING` | Optional ground-truth evaluation model                                                                                    |
| `JUDGE_LLM_TOKEN`, `JUDGE_LLM_ID`, `JUDGE_LLM_API_BASE`, `JUDGE_LLM_PROVIDER`, `JUDGE_LLM_THINKING`                                    | Optional judge evaluation model                                                                                           |
| `CODE_LLM_TOKEN`, `CODE_LLM_ID`, `CODE_LLM_API_BASE`, `CODE_LLM_PROVIDER`                                                              | Tool-calling model for data-generation enrichment skills                                                                  |
| `GRAPHRAG_LOCAL_QUERY_SKIP_TLS_VERIFY`                                                                                                   | TLS certificate verification setting for local GraphRAG queries                                                           |
| `ALLOW_DYNAMIC_LANGUAGE_SUPPORT`                                                                                                       | Enable fallback language detection during data generation                                                                 |
| `KFP_NAMESPACE`, `KFP_DATA_GENERATION_OUTPUT_PATH`, `KFP_DATA_INDEXING_OUTPUT_PATH`                                                    | Target project and pipeline data paths                                                                                    |
| `KFP_IMAGE_REGISTRY`                                                                                                                   | Registry for workflow, GUI, and plugin images                                                                             |
| `KFP_DATA_GENERATION_BASE_IMAGE_NAME`, `KFP_INDEXING_BASE_IMAGE_NAME`, `KFP_ANALYSIS_BASE_IMAGE_NAME`, `KFP_PIPELINE_TOOLS_IMAGE_NAME` | Pipeline image names                                                                                                      |
| `KFP_DATA_GENERATION_BASE_IMAGE_TAG`, `KFP_INDEXING_BASE_IMAGE_TAG`, `KFP_ANALYSIS_BASE_IMAGE_TAG`, `KFP_PIPELINE_TOOLS_IMAGE_TAG`     | Optional image tags; default to `BASE_VERSION`                                                                            |
| `CONSOLE_APP_IMAGE_NAME`, `CONSOLE_PLUGIN_IMAGE_NAME`, `CONSOLE_IMAGE_TAG`                                                             | Optional GUI and plugin image names and tag                                                                               |
| `CONSOLE_ROUTE_HOST`                                                                                                                   | Optional fully qualified Route host for the standalone GUI                                                                |
| `RHOAI_MCP_ENABLED`, `RHOAI_MCP_IMAGE`                                                                                                  | Enable the optional OpenShift AI MCP server and select its image                                                          |
| `MLFLOW_TRACKING_URI`, `MLFLOW_TRACKING_INSECURE_TLS`, `MLFLOW_TRACKING_AUTH`                                                          | MLflow endpoint, TLS setting, and authentication mode                                                                     |
| `RHOAI_MLFLOW_COST_MONITORING_ENABLED`                                                                                                  | Include model costs in MLflow logging when available                                                                      |
| `ASSET_LOADER`, `INSTALL_PREBUILT_INDEX`, `CUSTOM_EVALUATOR`                                                                           | Asset backend, sample knowledge graph upload, and evaluator                                                               |
| `LOGLEVEL`                                                                                                                             | Application logging level                                                                                                 |
| `OTEL_SERVICE_NAME`, `OTEL_NAMESPACE`, `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER`, `OTEL_EXPORTER_OTLP_TRACES_PROTOCOL`              | Optional tracing resources and exporter. The Makefile sets the bundled collector endpoint when `DEPLOY_OTEL=true`.        |
| `MLFLOW_TRACE_ENABLE_OTLP_DUAL_EXPORT`                                                                                                 | Export traces to both MLflow and OpenTelemetry. The Makefile enables this by default when an OTLP endpoint is configured. |
| `OTEL_SEMCONV_STABILITY_OPT_IN`                                                                                                        | OpenTelemetry semantic-convention setting                                                                                 |

Use `ANALYSIS_GOAL` to request a custom report section in a full
single-repository run. Use `PIPELINE_RUN_ID` to select a knowledge graph for
analysis-only runs or exports, and `--pipeline-run-id` for ad hoc queries.
Run `make help-all` for other Make overrides.

### Add external analysis metadata

To enrich an analyzed repository with data from a vulnerability scanner,
dependency analyzer, or other tool, put its JSON output in a `.code_metadata`
directory at that repository's root. The data-generation stage merges those
files into its dataset before building the knowledge graph. Each file must follow the
[code_metadata_schema.json](workflows/examples/code_understanding/assets/schemas/code_metadata_schema.json)
schema; fields that do not apply to a tool can be omitted.

### Build container images

Published images are used by default. If you change the application and need
your own images, set `KFP_IMAGE_REGISTRY` in `.env`, authenticate to that
registry, and build and push the images with Podman:

```sh
make build-images VERSION=my-build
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

