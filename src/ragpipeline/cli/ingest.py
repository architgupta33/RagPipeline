import argparse
import logging

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest documentation into the RAG pipeline")
    parser.add_argument(
        "--mode",
        choices=["full", "incremental"],
        required=True,
        help="full: rebuild everything; incremental: git-diff-based update",
    )
    parser.add_argument("--source", default=None, help="Specific source to ingest (default: all)")
    args = parser.parse_args()

    logger.info("Starting ingestion", extra={"mode": args.mode, "source": args.source})
    # TODO: wire to ingestion layer in Phase 1
    raise NotImplementedError("Ingestion pipeline not yet implemented")


if __name__ == "__main__":
    main()
