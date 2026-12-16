"""Studio's resumable music video workflow. One checkpoint per billable step."""

import json
import math
import tempfile
from pathlib import Path

import anyio
from app.models.task import TaskStatus
from app.repositories.mv_task_repository import MVTaskRepository
from app.repositories.user_repository import UserRepository
from app.services import mv_direction, mv_music_access, mv_soundtrack
from app.services.mv_assets import private_file
from app.services.mv_cast import bind_cast, register_art
from app.services.mv_generated_assets import create_cut, save_generated
from app.services.mv_production import KIND, owned_script, params
from app.services.mv_storyboard import (
    art_bytes,
    art_items,
    art_ref,
    attach_sheets,
    sheet_prompt,
    shot_images,
)
from app.services.providers.minimax_provider.h3 import H3Error, H3Provider


class MVError(RuntimeError):
    pass


class Production:
    def __init__(self, db, task):
        self.db = db
        self.uid = task.user_id
        self.tid = task.id
        self.s = params(task)
        self.scope = dict(task_id=self.tid, user_id=self.uid)

    def save(self, step):
        self.s["step"] = step
        updated = MVTaskRepository(self.db).checkpoint(
            self.tid, self.uid, json.dumps(self.s, ensure_ascii=False)
        )
        if not updated:
            raise MVError("制作任务已经停止")
        self.db.commit()

    async def artwork(self, count):
        s = self.s
        if "plan" not in s:
            self.save("Codex 正在拆解歌词、设计角色与场景")
            s["plan"] = await mv_direction.direct(s["lyrics"], s["brief"], count)
            self.save("分镜已保存")
        art = s.setdefault("art", [])
        for i, (kind, name, prompt) in enumerate(art_items(s["plan"])):
            if i < len(art):
                continue
            self.save(f"生成角色 · {name}" if i < 2 else f"生成场景 · {name}")
            img = await mv_direction.reference_image(prompt)
            asset = save_generated(self.db, **self.scope, kind="image", data=img)
            rid = register_art(
                self.db,
                **self.scope,
                script_id=s["script_id"],
                kind=kind,
                name=name,
                prompt=prompt,
                asset_id=asset.id,
            )
            art.append(art_ref(kind, name, prompt, asset, rid))
            self.save("角色与场景已存入素材库")
        bind_cast(
            self.db,
            user_id=self.uid,
            script_id=s["script_id"],
            characters=[a["record_id"] for a in art[:2]],
            scenes=[a["record_id"] for a in art[2:5]],
        )
        self.save("角色与场景已关联")
        for i in range(len(art) - 5, count // 4):
            self.save(f"绘制四宫格 · 第 {i+1} / {count//4} 张")
            prompt = sheet_prompt(s["plan"], 4 * i, s.get("durations"))
            img = await mv_direction.reference_image(
                prompt, [art_bytes(a) for a in art[:5]]
            )
            asset = save_generated(self.db, **self.scope, kind="image", data=img)
            art.append(art_ref("grid", f"镜头 {4*i+1}–{4*i+4}", prompt, asset, None))
            self.save("分镜宫格已保存")

    async def song(self, key):
        s = self.s
        if "audio_id" not in s:
            local = mv_soundtrack.using_mlx()
            trial = None
            if mv_music_access.separate_music():
                if local:
                    raise MVError("请只选择一种音乐来源。")
                key, trial = mv_music_access.music_credential()
            if not local:
                s["unconfirmed"] = "music"
            self.save(
                "正在校验本机 Music 3 母带" if local else "MiniMax 正在谱曲和演唱"
            )
            try:
                music = await mv_soundtrack.compose(key, s["lyrics"], s["music_prompt"])
            except mv_soundtrack.MusicUnknown:
                raise
            except mv_soundtrack.MusicError:
                s.pop("unconfirmed", None)
                self.save("音乐生成中断")
                raise
            audio = save_generated(self.db, **self.scope, kind="audio", data=music)
            if trial:
                mv_music_access.promote_after_decode(
                    trial, key, private_file(audio.file_url), audio.duration_ms
                )
            if local:
                audio.extra_metadata = {
                    **audio.extra_metadata,
                    "provider": "minimax-music3-mlx",
                }
            s.update(audio_id=audio.id, length=audio.duration_ms)
            s.pop("unconfirmed", None)
            self.save("音乐母带已保存")
        if not 2000 <= s["length"] <= 360000:
            raise MVError("不支持该母带时长，需要 2 秒到 6 分钟。")
        # 4 consecutive shots per sheet. Distribute remainders without drift.
        n = 4 * min(10, math.ceil(s["length"] / 30000))
        if s.get("direction"):
            n = len(s["plan"]["shots"])
            if s["length"] > n * 14940:
                raise MVError("母带超过预设分镜可承载的时长，请增加分镜。")
        marks = [round(i * s["length"] / n) for i in range(n + 1)]
        s["durations"] = [b - a for a, b in zip(marks, marks[1:])]
        return n

    async def videos(self, h3):
        s = self.s
        videos = s.setdefault("videos", [])
        provider = s.setdefault("provider_tasks", {})
        for i, shot in enumerate(s["plan"]["shots"]):
            if i < len(videos):
                continue
            self.save(f"H3 生成镜头 {i+1} / {len(s['durations'])} · {shot['name']}")
            length = s["durations"][i]
            if str(i) not in provider:
                panel, refs = shot_images(s, i)
                s["unconfirmed"] = f"h3-{i}"
                self.save(s["step"])
                try:
                    provider[str(i)] = await h3.submit(
                        shot["prompt"]
                        + "。保留手绘质感，人物只见背影、手部或剪影，不露脸，不出现文字。",
                        panel,
                        max(4, math.ceil((length + 60) / 1000)),
                        references=refs,
                    )
                except H3Error as exc:
                    if not getattr(exc, "uncertain", False):
                        s.pop("unconfirmed")
                        self.save(s["step"])
                    raise
                s.pop("unconfirmed")
                self.save(f"等待 H3 回传第 {i+1} 镜")
            with tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / "shot.mp4"
                await h3.download(provider[str(i)], target)
                asset = save_generated(
                    self.db, **self.scope, kind="video", data=target.read_bytes()
                )
            if asset.duration_ms < length:
                raise MVError(f"第 {i+1} 镜过短，已停止自动导出。")
            videos.append(
                dict(asset_id=asset.id, name=shot["name"], duration_ms=length)
            )
            self.save(f"已保存 {i+1} 个镜头")

    async def generate(self):
        s = self.s
        if s.get("timeline_id"):
            return
        if s.get("unconfirmed"):
            raise MVError("上次提交未收到确认，请检查服务商记录。")
        if mv_music_access.separate_music():
            await self.song(None)
        # A locked shot list permits pre-production without a soundtrack.
        if s.get("direction"):
            await self.artwork(len(s["plan"]["shots"]))
        self.save("核验 MiniMax 订阅")
        key = mv_soundtrack.subscription()
        h3 = H3Provider(key)
        try:
            await h3.check_plan()
            count = await self.song(key)
            if not s.get("direction"):
                await self.artwork(count)
            await self.videos(h3)
        finally:
            await h3.close()
        timeline = create_cut(
            self.db,
            **self.scope,
            episode_id=s["episode_id"],
            script_id=s["script_id"],
            title=s["title"],
            audio_id=s["audio_id"],
            reference_id=s["art"][5]["asset_id"],
            shots=s["videos"],
            enrich=lambda t: attach_sheets(self.db, t, s),
        )
        s["timeline_id"] = timeline.id
        self.save("时间轴和宫格已关联")


def produce(db, task_id, user_id):
    repo = MVTaskRepository(db)
    claimed = repo.claim(task_id, user_id)
    if not claimed:
        db.rollback()
        return
    db.commit()
    try:
        task = repo.get_user_task(task_id=task_id, user_id=user_id)
        job = Production(db, task)
        s = job.s
        user = UserRepository(db).get_by_id(user_id)
        if not user or not user.is_active or user.is_deleted or s.get("kind") != KIND:
            raise MVError("任务或账户不可用")
        script = owned_script(db, user_id, s["episode_id"], s["script_id"])
        if task.target_business_id != script.business_id:
            raise MVError("剧本归属有误")
        anyio.run(job.generate)
        from app.services.mv_export import export

        export(job, user)
    except Exception as exc:
        db.rollback()
        safe = (MVError, H3Error, mv_soundtrack.MusicError, mv_direction.DirectionError)
        message = (
            str(exc) if isinstance(exc, safe) else "当前步骤失败，已保存已完成的素材。"
        )
        repo.fail_if_status(task_id, user_id, TaskStatus.PROCESSING, message)
        db.commit()
