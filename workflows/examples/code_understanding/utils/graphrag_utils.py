import os
import ssl


def should_skip_tls() -> bool:
    return os.getenv("GRAPHRAG_LOCAL_QUERY_SKIP_TLS_VERIFY", "false").lower() in (
        "true",
        "1",
        "yes",
    ) or os.getenv("ENABLE_TLS_VERIFICATION", "true").lower() in ("false", "0", "no")


if should_skip_tls():
    _orig_create_default_context = ssl.create_default_context

    def _unverified_context(*args, **kwargs):
        ctx = _orig_create_default_context(*args, **kwargs)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx

    ssl.create_default_context = _unverified_context

import logging  # noqa: E402
from pathlib import Path  # noqa: E402

import graphrag.api as api  # noqa: E402
from graphrag.config.load_config import load_config  # noqa: E402

if should_skip_tls():
    import litellm as _litellm

    _litellm.ssl_verify = False

logging.basicConfig(level=os.environ.get("LOGLEVEL", "INFO").upper())
import pandas as pd  # noqa: E402


def is_empty_dir(path: str) -> bool:
    """Returns True if the directory at *path* exists but contains no entries."""
    return not any(os.scandir(path))


class DependencyAnalyzer:
    """Query GraphRAG for dependency analysis"""

    GIT_URL_REGEX = r"https?://(?:github|gitlab)\.com/[\w\-\.]+/[\w\-\.]+"

    def __init__(
        self,
        root_dir=".",
        git_slug: str = "",
        multi_repo: bool = False,
        pipeline_run_id: str = "",
    ):

        self.root_dir = root_dir

        self.git_slug = git_slug

        self.multi_repo = multi_repo

        self.pipeline_run_id = pipeline_run_id

        self._setup_configuration()

        self._setup_search()

        self._setup_prompts()

    def _setup_configuration(self):
        """Initialize instance configuration."""

    def _setup_search(self):
        """Initialize GraphRAG search"""
        entity_df = pd.read_parquet(f"{self.root_dir}/output/entities.parquet")

        relationship_df = pd.read_parquet(f"{self.root_dir}/output/relationships.parquet")

        text_unit_df = pd.read_parquet(f"{self.root_dir}/output/text_units.parquet")

        communities_df = pd.read_parquet(f"{self.root_dir}/output/communities.parquet")

        community_reports_df = pd.read_parquet(f"{self.root_dir}/output/community_reports.parquet")

        self.entity_df = entity_df

        self.relationship_df = relationship_df

        self.text_unit_df = text_unit_df

        self.communities_df = communities_df

        self.community_reports_df = community_reports_df

        self.community_level = (
            self._community_level_for_multi_repo()
            if self.multi_repo
            else (
                int(community_reports_df["level"].max())
                if not community_reports_df.empty and "level" in community_reports_df.columns
                else 0
            )
        )

    def _extract_indexed_git_urls(self) -> frozenset:
        """Return the set of unique git repository URLs found in REPOSITORY entity descriptions."""
        import re

        repo_mask = self.entity_df["type"].str.upper() == "REPOSITORY"
        return frozenset(
            url.rstrip(".,;").lower()
            for desc in self.entity_df.loc[repo_mask, "description"].dropna()
            for url in re.findall(self.GIT_URL_REGEX, str(desc), re.IGNORECASE)
        )

    def _community_level_for_multi_repo(self) -> int:
        """Return the minimum community level at which all git repository URLs
        found in REPOSITORY entity descriptions are cumulatively covered by
        community reports (levels 0..N)."""
        import re

        logging.info(
            "[multi_repo] Computing minimum community level to cover all repository URLs..."
        )

        all_git_urls = self._extract_indexed_git_urls()

        if not all_git_urls or self.community_reports_df.empty:
            return 0

        covered = set()
        for level, group in self.community_reports_df.sort_values("level").groupby("level"):
            content = group["full_content"].dropna().str.cat(sep=" ")
            covered |= {
                url.rstrip(".,;").lower()
                for url in re.findall(self.GIT_URL_REGEX, content, re.IGNORECASE)
            }
            if covered >= all_git_urls:
                logging.info(
                    f"[multi_repo] community_level={level} covers all "
                    f"{len(all_git_urls)} repo URLs"
                )
                return int(level)

        max_level = int(self.community_reports_df["level"].max())
        logging.warning(
            f"[multi_repo] Not all repo URLs covered; using max community_level={max_level}. "
            f"Missing: {all_git_urls - covered}"
        )
        return max_level

    def _setup_prompts(self):
        """Pre-load static prompt assets."""

        from loaders.default_asset_loader import DefaultAssetLoader

        loader = DefaultAssetLoader()

        def _load(path):

            try:

                prompt, _ = loader.download_prompt(path)

                return prompt

            except Exception as e:

                logging.warning(f"Could not preload prompt '{path}': {e}")

                return ""

        self.SYSTEM_PROMPT_DATA_EXTRACTION = _load("analysis/system-prompt/data-extraction")

        self.SYSTEM_PROMPT_RHEL_ADMIN = _load("analysis/system-prompt/rhel-admin")

        self.SYSTEM_PROMPT_CHARACTERIZATION_TESTS = _load(
            "analysis/system-prompt/characterization-tests"
        )

        self.POST_AMBLE = _load("analysis/post-amble/json-format")

        self.RHEL_8to10_CONTEXT = _load("analysis/additional-context/rhel8-to-10")

    def _find_dependencies(self, module_name):
        """Find all dependencies for a given module"""

        deps = self.relationship_df[
            (self.relationship_df["source"].str.contains(module_name, case=False))
            & (self.relationship_df["description"].str.contains("import|depend", case=False))
        ]

        results = []

        for _, row in deps.iterrows():
            results.append(
                {
                    "from": row["source"],
                    "to": row["target"],
                    "type": row["description"],
                    "weight": row.get("weight", 1.0),
                }
            )

        return results

    def _find_dependents(self, module_name):
        """Find all modules that depend on this module"""

        deps = self.relationship_df[
            (self.relationship_df["target"].str.contains(module_name, case=False))
            & (self.relationship_df["description"].str.contains("import|depend", case=False))
        ]

        results = []

        for _, row in deps.iterrows():

            results.append(
                {
                    "from": row["source"],
                    "to": row["target"],
                    "type": row["description"],
                    "weight": row.get("weight", 1.0),
                }
            )

        return results

    def _find_circular_dependencies(self):
        """Detect circular dependencies"""

        graph = {}

        for _, row in self.relationship_df.iterrows():

            source = row["source"]

            target = row["target"]

            if source not in graph:

                graph[source] = []

            graph[source].append(target)

        def _has_cycle(node, visited, rec_stack, path):

            visited.add(node)

            rec_stack.add(node)

            path.append(node)

            if node in graph:

                for neighbor in graph[node]:

                    if neighbor not in visited:

                        if _has_cycle(neighbor, visited, rec_stack, path):

                            return True

                    elif neighbor in rec_stack:

                        cycle_start = path.index(neighbor)

                        return path[cycle_start:]

            path.pop()

            rec_stack.remove(node)

            return False

        visited = set()

        cycles = []

        for node in graph:

            if node not in visited:

                rec_stack = set()

                path = []

                cycle = _has_cycle(node, visited, rec_stack, path)

                if cycle:

                    cycles.append(cycle)

        return cycles

    def _get_dependency_layers(self):
        """Identify architectural layers based on dependencies"""
        in_degree = {}

        for _, row in self.relationship_df.iterrows():

            target = row["target"]

            in_degree[target] = in_degree.get(target, 0) + 1

        layers = {}

        for entity in self.entity_df["title"]:

            if entity not in in_degree:

                layers[entity] = 0

        sorted_entities = sorted(in_degree.items(), key=lambda x: x[1])

        return {
            "leaf_modules": [k for k, v in sorted_entities[:5]],
            "intermediate_modules": [k for k, v in sorted_entities[5:15]],
            "top_modules": [k for k, v in sorted_entities[-5:]],
        }

    async def query_with_llm(
        self,
        question: str,
        retry_count: int = 3,
        use_global: bool = True,
        include_context: bool = False,
        bypass_index: bool = False,
        response_type: str = "Multiple Paragraphs",
    ):
        """
        Use LLM to answer a question.

        Args:
            question (str): The question to ask
            retry_count (int, optional): Number of times to retry the query. Defaults to 3.
            use_global (bool, optional): Whether to use GraphRAG's global search.
            Defaults to True (recommended for many larger-scale code
            comprehension tasks). Ignored when bypass_index is True.
            include_context (bool, optional): If True, return (result, context_data) tuple
            instead of just the result string. Defaults to False.
            bypass_index (bool, optional): If True, send the question directly to the
            configured LLM without using the GraphRAG index. Defaults to False.
        """
        num_tries_left = retry_count

        try:

            config = load_config(Path(self.root_dir))

            if bypass_index:

                logging.debug(
                    f"Bypassing index for prompt={question}. Sending question directly to LLM..."
                )

                from graphrag.language_model.manager import ModelManager

                llm_config = config.models.get("default_chat_model")

                if llm_config is None:
                    raise KeyError("No model named 'default_chat_model' found in config.models")

                chat_model = ModelManager().get_or_create_chat_model(
                    name="default_chat_model",
                    model_type=llm_config.type,
                    config=llm_config,
                )

                response = await chat_model.achat(question)

                result = response.output.content

                logging.debug(
                    f"Raw LLM response with bypass_index=True: {response.output.content}"
                )

                context_data = None

            else:

                if use_global:

                    _community_threshold = int(
                        os.getenv("GRAPHRAG_DYNAMIC_COMMUNITY_THRESHOLD", "50")
                    )

                    result, context_data = await api.global_search(
                        config=config,
                        entities=self.entity_df,
                        communities=self.communities_df,
                        community_reports=self.community_reports_df,
                        community_level=self.community_level,
                        response_type=response_type,
                        query=question,
                        dynamic_community_selection=(
                            False
                            if self.multi_repo
                            else len(self.communities_df) > _community_threshold
                        ),
                    )

                else:

                    result, context_data = await api.local_search(
                        config=config,
                        entities=self.entity_df,
                        communities=self.communities_df,
                        community_reports=self.community_reports_df,
                        text_units=self.text_unit_df,
                        relationships=self.relationship_df,
                        covariates=None,
                        community_level=self.community_level,
                        response_type=response_type,
                        query=question,
                    )

        except Exception as e:

            num_tries_left -= 1

            if num_tries_left > 0:

                logging.info(f"Retrying query ({num_tries_left} tries left): {e}")

                return await self.query_with_llm(
                    question,
                    retry_count=num_tries_left,
                    use_global=use_global,
                    include_context=include_context,
                    bypass_index=bypass_index,
                    response_type=response_type,
                )

            else:

                raise e

        if include_context:
            return result, context_data

        return result

    @staticmethod
    def download_graphrag_directory(
        download_dir: str,
        git_slug: str,
        multi_repo: bool,
        git_repo: str = "",
        namespace: str | None = None,
        pipeline_run_id: str = "",
    ):
        """Downloads GraphRAG index artifacts and prepares settings.

        Artifacts are downloaded into a staging subdirectory named after the artifact
        leaf, then moved into an ``output/`` subdirectory of ``download_dir`` so that
        ``DependencyAnalyzer._setup_search`` can find them at
        ``{download_dir}/output/*.parquet``.  ``settings.yaml`` is written to
        ``download_dir``.

        Args:
            download_dir: Root directory of the GraphRAG source.  After this call,
                parquet files are at ``{download_dir}/output/`` and
                ``settings.yaml`` is at ``{download_dir}/settings.yaml``.
            git_slug: Repository slug used to scope the artifact lookup.
            multi_repo: Whether the index spans multiple repositories.
            git_repo: Repository URL, used in error messages.

        Raises:
            Exception: If the index artifacts cannot be downloaded or staged.
        """
        import os
        import shutil
        import traceback

        from loaders.default_asset_loader import DefaultAssetLoader
        from utils.loader_utils import download_result_directory

        artifact_path = DefaultAssetLoader.get_log_results_artifact_path(
            DefaultAssetLoader.RESULTS_PATH_PREFIX_REPO_DATASETS,
            git_slug=git_slug,
            multi_repo=multi_repo,
        )

        artifact_download_dir = os.path.join(download_dir, os.path.basename(artifact_path))

        try:
            download_result_directory(
                git_slug=git_slug,
                download_dir=artifact_download_dir,
                results_prefix=DefaultAssetLoader.RESULTS_PATH_PREFIX_REPO_DATASETS,
                multi_repo=multi_repo,
                asset_tags={
                    "git_slug": git_slug,
                    "multi_repo": multi_repo,
                    "category": "indexing",
                    **({"pipeline_run_id": pipeline_run_id} if pipeline_run_id else {}),
                },
                namespace=namespace,
            )
        except Exception:
            logging.debug(traceback.format_exc())
            raise

        # DependencyAnalyzer._setup_search reads from {root_dir}/output/*.parquet, so move
        # the downloaded artifact directory into an output/ subdirectory of download_dir.
        output_dir = os.path.join(download_dir, "output")
        try:
            if os.path.exists(output_dir):
                shutil.rmtree(output_dir)
            shutil.move(artifact_download_dir, output_dir)
        except Exception as e:
            raise RuntimeError(
                f"Downloaded index to '{artifact_download_dir}' but could not stage it "
                f"at '{output_dir}': {e}"
            ) from e

        DependencyAnalyzer.prepare_settings(template_dir=output_dir, output_dir=download_dir)

    @staticmethod
    def prepare_settings(template_dir: str, output_dir: str):
        """Downloads and processes the GraphRAG settings template, writing the result to
        output_dir.

        Args:
            template_dir: Directory to download settings.yaml.in into.
            output_dir: Directory to write the processed settings.yaml into.
        """
        import string

        from loaders.default_asset_loader import DefaultAssetLoader

        DefaultAssetLoader().download("graphrag/settings.yaml.in", download_dir=template_dir)

        template_path = f"{template_dir}/settings.yaml.in"
        output_path = f"{output_dir}/settings.yaml"

        logging.info("Preparing settings...")

        try:

            with open(template_path) as f:
                content = string.Template(f.read())

            with open(output_path, "w") as f:
                f.write(content.substitute(os.environ))

        except KeyError as keyerr:
            raise ValueError(f"Required environment variable {keyerr} is not set")

    @staticmethod
    def _extract_column(context_data, key: str, columns: list[str]) -> list[str]:
        """Return non-null string values from the first matching column in a context DataFrame."""
        df = context_data.get(key, pd.DataFrame())
        if df is None or (hasattr(df, "empty") and df.empty):
            return []
        for col in columns:
            if col in df.columns:
                vals = df[col].dropna().astype(str).tolist()
                if vals:
                    return vals
        return []

    @staticmethod
    def extract_context_content(context_data) -> str:
        """Extracts and concatenates context text from GraphRAG context_data.

        Checks community reports (global search) and text-unit sources, entities,
        and relationships (local search) so the returned string reflects the full
        context the GraphRAG analyzer used to produce its answer.

        Args:
            context_data: The context_data dict returned by query_with_llm when
                include_context=True.

        Returns:
            A single string of all content values joined by a separator,
            or an empty string if context_data is missing or contains no usable content.
        """
        if not isinstance(context_data, dict):
            return ""

        sep = "\n\n---\n\n"
        extract = DependencyAnalyzer._extract_column
        sections = []

        for key, cols in (
            ("reports", ["full_content", "summary", "content"]),
            ("sources", ["text"]),
            ("entities", ["description"]),
            ("relationships", ["description"]),
        ):
            vals = extract(context_data, key, cols)
            if vals:
                sections.append(sep.join(vals))

        return sep.join(sections)

    def raw_data(self):
        """Return the raw dataframes used for analysis"""
        return {
            "entities": self.entity_df,
            "relationships": self.relationship_df,
            "communities": self.communities_df,
            "community_reports": self.community_reports_df,
            "text_units": self.text_unit_df,
        }

    async def _query_repository_diagram(self, prompt: str, git_urls: list[str]) -> str:
        if not git_urls:
            raise ValueError("The combined index contains no repository URLs for the diagram.")

        repositories = {f"repo{i}": url for i, url in enumerate(git_urls, start=1)}
        opening = ["```mermaid", "graph TD"]
        opening.extend(f'{node}["{url}"]' for node, url in repositories.items())
        prompt += (
            "\n\nUse these indexed repository declarations in order, "
            "including every repository even if there are more than 20:\n"
            + "\n".join([*opening, "```"])
            + "\nAdd evidenced edges as `repo1 --> repo2`, one per line before the closing fence."
        )
        for attempt in range(2):
            result = await self.query_with_llm(
                prompt, use_global=True, response_type="A single fenced Mermaid block"
            )
            lines = [line.strip() for line in result.splitlines() if line.strip()]
            if lines[: len(opening)] == opening and lines[-1:] == ["```"]:
                edges = (line.partition("-->") for line in lines[len(opening) : -1])
                if all(
                    source.strip() in repositories
                    and target.strip() in repositories
                    and source.strip() != target.strip()
                    for source, _, target in edges
                ):
                    return result.strip()
            if attempt == 0:
                logging.warning("Combined repository diagram failed Mermaid validation. Retrying.")

        raise ValueError(
            "Combined repository diagram failed Mermaid validation after two attempts."
        )

    async def generate_migration_report(self):
        """Generate a high-level migration report"""

        from loaders.asset_loader import AssetLoader
        from loaders.default_asset_loader import DefaultAssetLoader
        from utils.loader_utils import get_global_scoped_enrichment_dir
        from utils.pipeline_utils import get_pipeline_run_id

        loader = DefaultAssetLoader()

        # Ensure enrichment assets are available locally so num_prompts counts them.
        assets_dir = get_global_scoped_enrichment_dir(".")
        loader.load_results(
            download_dir=assets_dir,
            artifact_path=f"{AssetLoader.RESULTS_PATH_PREFIX_ENRICHMENTS}/.assets",
            tags={"category": "enrichments"},
        )

        effective_run_id = self.pipeline_run_id or get_pipeline_run_id()

        graphrag_prompts = [
            f"analysis/migration-report/{i}"
            for i in range(loader.num_prompts("analysis/migration-report"))
        ]

        enhanced_prompts = [
            f"analysis/migration-report/enhanced/{i}"
            for i in range(loader.num_prompts("analysis/migration-report/enhanced"))
        ]

        prompts = graphrag_prompts + enhanced_prompts

        answers = ["N/A"] * len(prompts)

        git_urls = sorted(self._extract_indexed_git_urls())

        git_urls_list = "\n".join("- " + url for url in git_urls)
        title = f"# Migration Report\n{git_urls_list}\n\n---\n"

        pipeline_scoped_report = ""
        shared_scope_report = ""

        for i, prompt_path in enumerate(prompts):

            logging.debug(f"answers = {answers}")

            logging.info(f"Generating report for prompt {prompt_path}...")

            prompt, meta = loader.download_prompt(
                prompt_path,
                system_prompt_data_extraction=self.SYSTEM_PROMPT_DATA_EXTRACTION,
                system_prompt_rhel_admin=self.SYSTEM_PROMPT_RHEL_ADMIN,
                system_prompt_characterization_tests=self.SYSTEM_PROMPT_CHARACTERIZATION_TESTS,
                additional_context=self.RHEL_8to10_CONTEXT,
                answers=answers,
                post_amble=self.POST_AMBLE,
                multi_repo=self.multi_repo,
            )

            skip_prompt = (
                meta.get("skip_prompt") == "multi_repo"
                if self.multi_repo
                else meta.get("skip_prompt") == "single_repo"
            )

            prompt_run_id = meta.get("pipeline_run_id")
            if prompt_run_id and prompt_run_id != effective_run_id:
                logging.info("Skipping prompt %s (pipeline_run_id mismatch)", prompt_path)
                continue

            if not skip_prompt:

                bypass_index = prompt_path.startswith("analysis/migration-report/enhanced")

                use_global = self.multi_repo or meta.get("search_mode") != "local"

                if self.multi_repo and prompt_path == "analysis/migration-report/0":
                    result = await self._query_repository_diagram(prompt, git_urls)
                else:
                    result = await self.query_with_llm(
                        prompt, bypass_index=bypass_index, use_global=use_global
                    )

                result = f"{meta.get('title')}\n\n{result}"

                answers[i] = result

                if prompt_run_id:
                    pipeline_scoped_report += f"{result}\n\n"
                else:
                    shared_scope_report += f"{result}\n\n"

        from utils.visualization_utils import log_interactive_dependency_graph

        log_interactive_dependency_graph(self)

        return f"{title}{pipeline_scoped_report}{shared_scope_report}"

    async def generate_report(self, service_name: str):

        deps = self._find_dependencies(service_name)

        logging.info(f"Dependencies for {service_name}:")

        for dep in deps:

            logging.info(f"  {dep['from']} -> {dep['to']} ({dep['type']})")

        dependents = self._find_dependents("database")

        logging.info("\nModules depending on database:")

        for dep in dependents:

            logging.info(f"  {dep['from']} -> {dep['to']}")

        # cycles = self._find_circular_dependencies()

        # if cycles:

        #     logging.info("\n⚠️  Circular dependencies found:")

        #     print(cycles)

        #     for cycle in cycles:

        #         logging.info(f"  {' -> '.join(cycle)}")

        layers = self._get_dependency_layers()

        logging.info("\nArchitectural Layers:")

        logging.info(f"  Leaf modules (no dependencies): {layers['leaf_modules']}")

        logging.info(f"  Top modules (many dependencies): {layers['top_modules']}")
