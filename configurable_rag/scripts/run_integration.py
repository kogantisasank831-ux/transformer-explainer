"""Run explicitly selected live integrations. Missing settings fail, never silently skip."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

TARGETS = {
    "tracking": ["test_tracking.py"],
    "elasticsearch": [
        "test_servers.py::test_search_backend[elasticsearch]",
        "test_access.py::test_only_named_people_find_a_document[elasticsearch]",
    ],
    "qdrant": [
        "test_servers.py::test_search_backend[qdrant]",
        "test_access.py::test_only_named_people_find_a_document[qdrant]",
    ],
    "pgvector": [
        "test_servers.py::test_search_backend[pgvector]",
        "test_access.py::test_only_named_people_find_a_document[pgvector]",
        "test_servers.py::test_live_sql[postgresql]",
        "test_servers.py::test_vector_index_never_hides_rows_of_a_small_tenant[pgvector]",
        "test_written_sql.py::test_written_sql[postgresql]",
    ],
    "mariadb-search": [
        "test_servers.py::test_search_backend[mariadb]",
        "test_access.py::test_only_named_people_find_a_document[mariadb]",
        "test_servers.py::test_vector_index_never_hides_rows_of_a_small_tenant[mariadb]",
        "test_mariadb_search.py",
    ],
    "mysql": ["test_servers.py::test_live_sql[mysql]", "test_written_sql.py::test_written_sql[mysql]"],
    "mariadb": ["test_servers.py::test_live_sql[mariadb]", "test_written_sql.py::test_written_sql[mariadb]"],
    "model": ["test_models.py::test_hosted_answer"],
    "context": ["test_models.py::test_hosted_context"],
    "gold-evaluation": ["test_models.py::test_real_dataset"],
    "embeddings": ["test_models.py::test_remote_embeddings"],
    "proxy": ["test_models.py::test_proxy_guardrail"],
    "pdf-native": ["test_models.py::test_pdf_extraction[native]"],
    "pdf-ocr": ["test_models.py::test_pdf_extraction[ocr]"],
    "pdf-vlm": ["test_models.py::test_pdf_extraction[vlm]"],
    "pdf-remote": ["test_models.py::test_pdf_extraction[remote]"],
    "local-models": ["test_models.py::test_local_embedding_reranking_and_tokenizer"],
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("targets", nargs="+", choices=sorted(TARGETS))
    parser.add_argument("--report", default="integration-results.xml", help="JUnit XML output path")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    selected = list(
        dict.fromkeys(f"tests/integration/{node}" for target in args.targets for node in TARGETS[target])
    )
    env = {**os.environ, "RAG_REQUIRE_INTEGRATION": "1"}
    return subprocess.call(
        [sys.executable, "-m", "pytest", "-q", "-rs", *selected, "--junitxml", args.report], cwd=root, env=env
    )


if __name__ == "__main__":
    raise SystemExit(main())
