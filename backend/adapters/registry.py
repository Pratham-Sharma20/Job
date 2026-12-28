"""Dispatch configured ATS sources with isolated metrics per company."""
from adapters.boards import READERS, fetch_board
from adapters.kula import scrape_kula_board
from adapters.linkedin_guest import scrape_linkedin_guest_company
from adapters.successfactors import scrape_successfactors_site
from filters import is_india_location
from pipeline import PipelineMetrics, process_jobs_batch


def run_smartrecruiters(company, config, metrics):
    options = config.get("options", {})
    seen = set()
    errors = []
    for query in options.get("queries", [""]):
        scoped = dict(config, options=dict(options, queries=[query]))
        try:
            for row in fetch_board(company, scoped):
                if row["job_id"] in seen:
                    continue
                seen.add(row["job_id"])
                process_jobs_batch([row], metrics, geography_mode=config.get("geography"))
        except Exception as exc:
            errors.append(str(exc))
    metrics.finish("ERROR" if errors else "SUCCESS", errors[0] if errors else None)
    return metrics


LEGACY_PROVIDERS = {
    "kula": scrape_kula_board,
    "successfactors": scrape_successfactors_site,
    "linkedin_guest": scrape_linkedin_guest_company,
}


def run_configured(company, config, metrics=None):
    provider = config["provider"]
    metrics = metrics or PipelineMetrics(f"{company} ({provider.capitalize()})", defer_notifications=True)
    try:
        if provider in READERS:
            mode = config.get("geography")
            if provider == "smartrecruiters":
                return run_smartrecruiters(company, config, metrics)
            jobs = list(fetch_board(company, config))
            if config.get("india_only") and not mode:
                jobs = [job for job in jobs if is_india_location(job["location"])]
            process_jobs_batch(jobs, metrics, geography_mode=mode)
            metrics.finish()
        else:
            options = {k: v for k, v in config.items()
                       if k not in {"provider", "enabled", "tags", "domain"}}
            LEGACY_PROVIDERS[provider](company=company, metrics=metrics, **options)
    except Exception as exc:
        metrics.finish(status="ERROR", error_message=str(exc))
    return metrics
