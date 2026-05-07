import argparse
import logging

from ragpipeline.utils.utils import configure_logging

logger = logging.getLogger(__name__)


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(description="Query the RAG pipeline")
    parser.add_argument("question", type=str, help="Question to ask")
    parser.add_argument("--source", default=None, help="Filter by source library")
    args = parser.parse_args()

    logger.info("Received query", extra={"question": args.question, "source": args.source})
    # TODO: wire to retrieval + generation in Phase 3
    raise NotImplementedError("Query pipeline not yet implemented")


if __name__ == "__main__":
    main()
