"""Observe one authenticated local launch and deliver its verified private render."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path

from app.repositories.mv_task_repository import MVTaskRepository
from app.repositories.timeline_repository import MediaAssetRepository
from app.services.mv_assets import owned_file
from app.services.mv_production import KIND, params, view


def _write(root, name, chunks, expected=None):
    # Never expose partial files. The destination is a dedicated, private mount.
    digest = hashlib.sha256()
    with tempfile.NamedTemporaryFile(dir=root, delete=False) as tmp:
        path = Path(tmp.name)
        try:
            for chunk in chunks:
                digest.update(chunk)
                tmp.write(chunk)
            tmp.flush()
            os.fsync(tmp.fileno())
            if expected is None:
                path.replace(root / name)
            elif tmp.tell() and digest.hexdigest() == expected:
                path.replace(root / name)
            else:
                raise ValueError("Invalid render checksum")
        finally:
            path.unlink(missing_ok=True)


def _deliver(db, uid, state, root):
    job = MVTaskRepository(db).render_job(state["render_job_id"])
    if not (
        job
        and job.status == "succeeded"
        and job.created_by == uid
        and job.timeline_id == state["timeline_id"]
        and not job.is_deleted
    ):
        raise ValueError("Invalid render job")
    url = (job.log or {}).get("output_url")
    source, mime = owned_file(db, url, uid)
    asset = MediaAssetRepository(db).find_by_location(asset_type="video", file_url=url)
    if not (
        mime == "video/mp4"
        and source.parent.name == "renders"
        and asset
        and asset.id == job.output_asset_id
        and asset.hash
        and (asset.extra_metadata or {}).get("render_job_id") == job.id
    ):
        raise ValueError("Invalid render asset")
    name = f'mv-{state["task_id"]}-{job.id}-{asset.hash[:12]}.mp4'
    if not all(c in "0123456789abcdef" for c in asset.hash) or len(asset.hash) != 64:
        raise ValueError("Invalid file hash")
    with source.open("rb") as stream:
        _write(root, name, iter(lambda: stream.read(1024 * 1024), b""), asset.hash)
    return name


def checkpoint(db, uid, tid, root):
    task = MVTaskRepository(db).get_user_task(task_id=tid, user_id=uid)
    if not task or params(task).get("kind") != KIND:
        raise ValueError("Invalid production")
    state = view(db, task)
    data = {
        k: state[k] for k in ("task_id", "status", "completed_shots", "total_shots")
    }
    if state["status"] == "completed":
        data["file"] = _deliver(db, uid, state, root)
    if state["status"] == "failed":
        # Don't put prompts, diagnostics from providers or credentials on the host.
        data["failure"] = (
            "dns" if (state["error"] or "").startswith("无法解析 ") else "studio"
        )
    _write(root, "status.json", [json.dumps(data).encode()])
    return data


def follow(factory, uid, tid, root):
    deadline = time.monotonic() + 5 * 3600
    while time.monotonic() < deadline:
        with factory() as db:
            data = checkpoint(db, uid, tid, root)
        if data["status"] not in ("pending", "processing"):
            return data["status"] == "completed"
        time.sleep(10)
    return False
