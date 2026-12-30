"""Run the news pipeline once from the command line:  python -m app.jobs.run_pipeline"""
from app.core.db import SessionLocal
from app.core.logging import setup_logging
from app.services.pipeline import run_pipeline


def main() -> None:
    setup_logging()
    with SessionLocal() as db:
        run = run_pipeline(db)
        print(f"status={run.status} fetched={run.items_fetched} new={run.items_new} "
              f"merged={run.duplicates_merged} summarized={run.stories_summarized}")
        if run.errors:
            print("errors:\n" + run.errors)


if __name__ == "__main__":
    main()
