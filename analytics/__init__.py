"""Modular DuckDB + SQL Star Schema Analytics Layer (WP-AE1 & WP-AE3)."""


def __getattr__(name: str):
    if name == "run_analytics_pipeline":
        from .run_pipeline import run_analytics_pipeline

        return run_analytics_pipeline
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["run_analytics_pipeline"]
