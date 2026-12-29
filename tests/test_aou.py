"""rapidaudit.aou: cached URL downloads and the guarded BigQuery query (faked, no network)."""
import hashlib
import sys
import types
import urllib.request

import pandas as pd
import pytest

from rapidaudit import aou

ABC_SHA = hashlib.sha256(b"abc").hexdigest()


def _fake_urlretrieve(calls):
    def fake(url, dest):
        calls.append((url, dest))
        with open(dest, "wb") as fh:
            fh.write(b"abc")
    return fake


def test_download_url_cached_verifies_sha256(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(urllib.request, "urlretrieve", _fake_urlretrieve(calls))
    p = aou.download_url_cached("https://example.org/x.tsv", "x.tsv", tmp_path, sha256=ABC_SHA)
    assert p == tmp_path / "x.tsv" and p.read_bytes() == b"abc"
    assert len(calls) == 1
    again = aou.download_url_cached("https://example.org/x.tsv", "x.tsv", tmp_path,
                                    sha256=ABC_SHA)
    assert again == p and len(calls) == 1  # cache hit: no second download


def test_download_url_cached_wrong_sha256_raises_and_deletes(tmp_path, monkeypatch):
    monkeypatch.setattr(urllib.request, "urlretrieve", _fake_urlretrieve([]))
    with pytest.raises(ValueError, match="sha256"):
        aou.download_url_cached("https://example.org/y.tsv", "y.tsv", tmp_path, sha256="0" * 64)
    assert not (tmp_path / "y.tsv").exists()


def test_download_url_cached_checks_sha256_of_cached_file(tmp_path, monkeypatch):
    (tmp_path / "z.tsv").write_bytes(b"stale")
    monkeypatch.setattr(urllib.request, "urlretrieve", _fake_urlretrieve([]))
    with pytest.raises(ValueError, match="sha256"):
        aou.download_url_cached("https://example.org/z.tsv", "z.tsv", tmp_path, sha256=ABC_SHA)
    assert not (tmp_path / "z.tsv").exists()


def _broken_urlretrieve(calls):
    def fake(url, dest):
        calls.append((url, dest))
        with open(dest, "wb") as fh:
            fh.write(b"ab")          # a partial file, then the connection drops
        raise OSError("connection reset")
    return fake


def test_download_url_cached_partial_download_is_not_cached(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(urllib.request, "urlretrieve", _broken_urlretrieve(calls))
    with pytest.raises(OSError):
        aou.download_url_cached("https://example.org/x.tsv", "x.tsv", tmp_path)
    assert calls[0][1] == tmp_path / "x.tsv.part"     # written beside, renamed on success
    assert not (tmp_path / "x.tsv").exists() and not (tmp_path / "x.tsv.part").exists()
    monkeypatch.setattr(urllib.request, "urlretrieve", _fake_urlretrieve(calls))
    p = aou.download_url_cached("https://example.org/x.tsv", "x.tsv", tmp_path)
    assert p.read_bytes() == b"abc" and len(calls) == 2


def test_download_url_cached_ignores_leftover_part_and_checks_fresh_hash(tmp_path,
                                                                        monkeypatch):
    (tmp_path / "x.tsv.part").write_bytes(b"a")      # from a killed earlier run
    calls = []
    monkeypatch.setattr(urllib.request, "urlretrieve", _fake_urlretrieve(calls))
    p = aou.download_url_cached("https://example.org/x.tsv", "x.tsv", tmp_path,
                                sha256=ABC_SHA)
    assert p.read_bytes() == b"abc" and len(calls) == 1
    assert not (tmp_path / "x.tsv.part").exists()
    with pytest.raises(ValueError, match="sha256"):
        aou.download_url_cached("https://example.org/y.tsv", "y.tsv", tmp_path,
                                sha256="0" * 64)
    assert not (tmp_path / "y.tsv").exists() and not (tmp_path / "y.tsv.part").exists()


def test_download_cached_partial_download_is_not_cached(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(urllib.request, "urlretrieve", _broken_urlretrieve(calls))
    with pytest.raises(OSError):
        aou.download_cached("2026-06-02", "mondo_nodes.tsv", tmp_path)
    dest = tmp_path / "2026-06-02_mondo_nodes.tsv"
    assert calls[0][1] == tmp_path / "2026-06-02_mondo_nodes.tsv.part"
    assert not dest.exists() and not (tmp_path / "2026-06-02_mondo_nodes.tsv.part").exists()
    monkeypatch.setattr(urllib.request, "urlretrieve", _fake_urlretrieve(calls))
    assert aou.download_cached("2026-06-02", "mondo_nodes.tsv", tmp_path).read_bytes() == b"abc"


class _Cfg:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class _Param:
    def __init__(self, name, typ, value):
        self.name, self.type, self.value = name, typ, value


class _Job:
    def __init__(self, cfg):
        self.cfg = cfg
        self.total_bytes_processed = getattr(cfg, "_dry_bytes", 0)
        self.total_bytes_billed = 5e9
        self.slot_millis = 7_200_000  # 2 slot-hours

    def result(self):
        return self

    def to_dataframe(self):
        return pd.DataFrame({"n": [1]})


class _Client:
    def __init__(self, dry_bytes):
        self.dry_bytes = dry_bytes
        self.jobs = []

    def query(self, sql, job_config=None):
        self.jobs.append(job_config)
        job = _Job(job_config)
        if getattr(job_config, "dry_run", False):
            job.total_bytes_processed = self.dry_bytes
        return job


@pytest.fixture
def fake_bigquery(monkeypatch):
    bq = types.ModuleType("google.cloud.bigquery")
    bq.QueryJobConfig = _Cfg
    bq.ArrayQueryParameter = _Param
    bq.ScalarQueryParameter = _Param
    cloud = types.ModuleType("google.cloud")
    cloud.bigquery = bq
    google = types.ModuleType("google")
    google.cloud = cloud
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.cloud", cloud)
    monkeypatch.setitem(sys.modules, "google.cloud.bigquery", bq)


def test_guarded_query_refuses_over_cap(fake_bigquery):
    client = _Client(300e9)
    stats = {}
    with pytest.raises(RuntimeError, match="--max-gb"):
        aou.guarded_query(client, "SELECT 1", None, max_gb=200, timeout_min=30,
                          label="big", stats=stats)
    assert len(client.jobs) == 1 and client.jobs[0].dry_run  # the real job never ran
    assert stats == {}


def test_guarded_query_runs_with_caps_and_accumulates_stats(fake_bigquery, capsys):
    client = _Client(10e9)
    stats = {"gb_billed": 1.0}
    df = aou.guarded_query(client, "SELECT @a, @b", {"a": ("INT64", [1, 2]), "b": ("STRING", "x")},
                           max_gb=200, timeout_min=30, label="small", stats=stats)
    assert list(df["n"]) == [1]
    dry, real = client.jobs
    assert dry.dry_run and not real.__dict__.get("dry_run")
    assert real.maximum_bytes_billed == int(200e9) and real.job_timeout_ms == 30 * 60_000
    assert [(p.name, p.type, p.value) for p in real.query_parameters] == [
        ("a", "INT64", [1, 2]), ("b", "STRING", "x")]
    assert stats["gb_billed"] == pytest.approx(6.0)
    assert stats["slot_hours"] == pytest.approx(2.0)
    err = capsys.readouterr().err
    assert "small" in err and "GB" in err and "slot-hours" in err
