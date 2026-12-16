"""Build a series of native Studio 2x2 storyboard sheets with per-shot bindings."""

import hashlib
import io
from datetime import datetime, timezone

from app.models.timeline import MediaAsset
from app.services.mv_assets import private_file
from app.services.storyboard.grid_storyboard_prompt_bridge import (
    build_grid_storyboard_panels,
    build_grid_storyboard_sheet_prompt,
    grid_layout,
)
from app.services.storyboard.grid_storyboard_sheet_spec import (
    apply_grid_storyboard_sheet_to_spec,
)
from PIL import Image


def art_items(plan):
    for kind, items in [("character", plan["characters"]), ("scene", plan["scenes"])]:
        for item in items:
            theme = (
                "单人全身，原创成年人，背影，服饰和轮廓清楚，纯净背景。"
                if kind == "character"
                else "无人环境全景，清楚交代空间层次与光源。"
            )
            yield kind, item["name"], plan["reference_prompt"] + theme + item["prompt"]


def sheet_prompt(plan, start, durations=None):
    # Shots are bound to the grid at H3 submission. For drawing a grid instead
    # reference the two cast cards followed by the three environment cards.
    clips = []
    marks = durations or [1000] * len(plan["shots"])
    for i, shot in enumerate(plan["shots"][start : start + 4], start):
        cast = "、".join(f"图{k+1}" for k in shot["cast"]) or "空镜无人"
        direction = shot["prompt"].partition("。")[2] or shot["prompt"]
        clips.append(
            dict(
                clip_id=f"mv_{i+1:03d}",
                start_ms=sum(marks[:i]),
                end_ms=sum(marks[: i + 1]),
                prompt=f"场景图{shot['scene']+3}，出镜：{cast}。{direction}",
            )
        )
    spec = {"tracks": [{"track_type": "video", "clips": clips}]}
    panels = build_grid_storyboard_panels(spec, 4)
    prompt = build_grid_storyboard_sheet_prompt(
        panels, style=plan["reference_prompt"], landscape=True
    )
    return (
        "严格二乘二四宫格，四个等大横幅，中央水平线和垂直线精确平分，"
        "窄分隔线，无字无编号。人物只取背影、手部或剪影，不能看清五官。\n" + prompt
    )


def art_bytes(item):
    return private_file(item["url"]).read_bytes()


def panel_bytes(sheet, index):
    # Crop a generated *sheet*, never any user-supplied photo or external URL.
    layout = grid_layout(4)
    with Image.open(io.BytesIO(sheet), formats=["PNG"]) as im:
        w, h = im.width // layout.columns, im.height // layout.rows
        row, col = divmod(index, layout.columns)
        x, y = col * w, row * h
        cell = im.crop((x + 8, y + 5, x + w - 8, y + h - 5))
        buffer = io.BytesIO()
        cell.save(buffer, "PNG")
        return buffer.getvalue()


def shot_images(state, i):
    shot = state["plan"]["shots"][i]
    art = state["art"]
    first = panel_bytes(art_bytes(art[5 + i // 4]), i % 4)
    refs = [art_bytes(art[2 + shot["scene"]])]
    refs.extend(art_bytes(art[k]) for k in shot["cast"])
    return first, refs


def attach_sheets(db, timeline, state):
    spec = timeline.spec
    art = state["art"]
    clips = spec["tracks"][0]["clips"]
    for i, (clip, shot) in enumerate(zip(clips, state["plan"]["shots"], strict=True)):
        env = art[2 + shot["scene"]]
        clip.update(
            scene_id=str(env["record_id"]),
            scene_number=shot["scene"] + 1,
            video_prompt=shot["prompt"],
            ai_prompt=shot["prompt"],
            source_refs={
                "virtual_ip_ids": [art[k]["record_id"] for k in shot["cast"]],
                "environment_id": env["record_id"],
                "h3_task_id": state["provider_tasks"][str(i)],
            },
        )
    sheets = []
    all_panels = []
    for n, artwork in enumerate(art[5:]):
        start = n * 4
        subset = {
            "tracks": [{"track_type": "video", "clips": clips[start : start + 4]}]
        }
        panels = build_grid_storyboard_panels(subset, 4)
        for j, panel in enumerate(panels, start + 1):
            panel["panel_id"] = f"grid_panel_{j:03d}"
        spec = apply_grid_storyboard_sheet_to_spec(
            spec,
            panels=panels,
            sheet_media_asset=db.get(MediaAsset, artwork["asset_id"]),
            panel_count=4,
            columns=2,
            rows=2,
            prompt_sha256=artwork["prompt_hash"],
            source_timeline_version=timeline.version,
            generated_at=datetime.now(timezone.utc).isoformat(),
        )
        view = spec["support_views"]["storyboard_grid"]
        all_panels.extend(view["panels"])
        sheets.append(view["sheet"])
    view.update(sheet=sheets[0], sheets=sheets, panels=all_panels)
    timeline.spec = spec


def art_ref(kind, name, prompt, asset, record_id):
    return dict(
        kind=kind,
        name=name,
        prompt_hash=hashlib.sha256(prompt.encode()).hexdigest(),
        url=asset.file_url,
        asset_id=asset.id,
        record_id=record_id,
    )
