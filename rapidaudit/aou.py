"""AoU Workbench I/O: the workspace env, BigQuery queries against the CDR (plain and
guarded by a dry run, byte cap and timeout), and the cached Mondo / URL downloads.

`download_cached` is copied from CHARMPheno analysis/cloud/anchor_selection_cloud.py
(`_download_cached`, commit 220ed138), changed to download via a `.part` file. `guarded_query` follows aou-on-mondo
aou_mondo/vocab.py `BigQueryUsage.run` (commit b7ed5fb).
"""
from __future__ import annotations

import hashlib
import os
import sys
import time
import urllib.request
from pathlib import Path

_MONDO_RELEASE = (
    "https://github.com/monarch-initiative/mondo/releases/download/v{v}/{f}"
)


def workspace_env() -> tuple[str, str]:
    """(WORKSPACE_CDR, GOOGLE_CLOUD_PROJECT), or exit if `.workspace_env` wasn't sourced."""
    cdr, billing = os.environ.get("WORKSPACE_CDR"), os.environ.get("GOOGLE_CLOUD_PROJECT")
    if not cdr or not billing:
        raise SystemExit("WORKSPACE_CDR and GOOGLE_CLOUD_PROJECT must be set (source "
                         ".workspace_env; the make targets do)")
    return cdr, billing


def _fetch(url: str, dest: Path, sha256: str | None = None) -> None:
    """Download `url` to `dest` via `dest.part`, renamed only once complete (and, with
    `sha256`, matching it), so an interrupted or corrupt download never looks cached."""
    part = dest.with_name(dest.name + ".part")
    part.unlink(missing_ok=True)
    try:
        urllib.request.urlretrieve(url, part)  # noqa: S310 (pinned release URLs)
        if sha256 is not None:
            got = _sha256(part)
            if got != sha256.lower():
                raise ValueError(f"{dest.name}: sha256 {got} does not match the pinned "
                                 f"{sha256} (download removed; re-run to try again)")
        part.replace(dest)
    finally:
        part.unlink(missing_ok=True)


def download_cached(version: str, filename: str, cache_dir: Path) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    dest = cache_dir / f"{version}_{filename}"
    if dest.exists() and dest.stat().st_size > 0:
        sys.stderr.write(f"[mondo] cache hit {dest}\n")
        return dest
    url = _MONDO_RELEASE.format(v=version, f=filename)
    sys.stderr.write(f"[mondo] downloading {url}\n")
    _fetch(url, dest)
    return dest


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download_url_cached(url: str, name: str, cache_dir: Path,
                        sha256: str | None = None) -> Path:
    """Download `url` to `cache_dir/name` unless already there (via `name.part`, renamed
    on success). With `sha256`, the file (fresh or cached) must match it; a mismatch
    deletes the file and raises ValueError."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    dest = cache_dir / name
    if dest.exists() and dest.stat().st_size > 0:
        sys.stderr.write(f"[download] cache hit {dest}\n")
        if sha256 is not None:
            got = _sha256(dest)
            if got != sha256.lower():
                dest.unlink()
                raise ValueError(f"{name}: sha256 {got} does not match the pinned {sha256} "
                                 f"(file removed; re-run to download again)")
    else:
        sys.stderr.write(f"[download] {url}\n")
        _fetch(url, dest, sha256)
    return dest


def bq_client(billing_project: str):
    from google.cloud import bigquery
    return bigquery.Client(project=billing_project)


def _query_params(bigquery, params: dict | None) -> list:
    """name -> (type, value) as BigQuery parameters; a list/tuple value is an ARRAY."""
    return [bigquery.ArrayQueryParameter(k, t, list(v)) if isinstance(v, (list, tuple))
            else bigquery.ScalarQueryParameter(k, t, v)
            for k, (t, v) in (params or {}).items()]


def query(client, sql: str, params: dict | None = None):
    """Run `sql` and return a pandas DataFrame. `params` maps name -> (type, value);
    a list/tuple value becomes an ARRAY<type> parameter, anything else a scalar."""
    from google.cloud import bigquery
    qp = _query_params(bigquery, params)
    job = client.query(sql, job_config=bigquery.QueryJobConfig(query_parameters=qp))
    return job.result().to_dataframe()


def dry_run_bytes(client, sql: str, params: dict | None = None) -> int:
    """Bytes BigQuery would bill for `sql` (a dry run: nothing is read or charged)."""
    from google.cloud import bigquery
    qp = _query_params(bigquery, params)
    job = client.query(sql, job_config=bigquery.QueryJobConfig(
        query_parameters=qp, dry_run=True, use_query_cache=False))
    return int(job.total_bytes_processed or 0)


def guarded_query(client, sql: str, params: dict | None, *, max_gb: float,
                  timeout_min: float, label: str, stats: dict):
    """`query` with guard rails: dry-run first and print the GB it would read; refuse above
    `max_gb`; otherwise run with `maximum_bytes_billed` = `max_gb` and a `timeout_min`
    job timeout, print GB billed / slot-hours / seconds, and add the first two into
    `stats["gb_billed"]` / `stats["slot_hours"]`. Same `params` convention as `query`."""
    from google.cloud import bigquery
    qp = _query_params(bigquery, params)
    timeout_ms = int(float(timeout_min) * 60_000)
    dry = client.query(sql, job_config=bigquery.QueryJobConfig(
        query_parameters=qp, dry_run=True, use_query_cache=False))
    est = (dry.total_bytes_processed or 0) / 1e9
    sys.stderr.write(f"[bq] {label}: dry run {est:.1f} GB to read "
                     f"(cap {max_gb:.0f} GB, timeout {timeout_ms // 60000} min)\n")
    sys.stderr.flush()
    if est > max_gb:
        raise RuntimeError(f"{label}: would read {est:.1f} GB, over the cap of "
                           f"{max_gb:.0f} GB (raise --max-gb to allow)")
    t0 = time.time()
    job = client.query(sql, job_config=bigquery.QueryJobConfig(
        query_parameters=qp, maximum_bytes_billed=int(max_gb * 1e9),
        job_timeout_ms=timeout_ms))
    df = job.result().to_dataframe()
    gb = (job.total_bytes_billed or 0) / 1e9
    sh = (job.slot_millis or 0) / 3.6e6
    stats["gb_billed"] = stats.get("gb_billed", 0.0) + gb
    stats["slot_hours"] = stats.get("slot_hours", 0.0) + sh
    sys.stderr.write(f"[bq] {label}: {gb:.1f} GB billed, {sh:.2f} slot-hours, "
                     f"{time.time() - t0:.0f} s\n")
    sys.stderr.flush()
    return df
