"""Offline host-provider tests. No model, Docker daemon, or API keys required."""

import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

SOURCE = (
    Path(__file__).resolve().parents[1]
    / "app/services/providers/minimax_provider/music_mlx.py"
)
SPEC = importlib.util.spec_from_file_location("music_mlx", SOURCE)
music = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(music)


class MusicMlxTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.draft = self.root / "draft.json"
        self.write_draft()
        self.args = ["--draft", str(self.draft)]
        self.logs = io.StringIO()
        self.enter(redirect_stdout(self.logs))
        self.enter(redirect_stderr(self.logs))
        self.hub, self.model = Mock(), Mock()
        self.hub.snapshot_download.return_value = "/test/snapshot"
        self.model.Music3Pipeline.return_value.generate.side_effect = (
            lambda request, output: Path(output).write_bytes(b"stub WAV")
        )
        self.enter(
            patch.dict(
                sys.modules,
                {"huggingface_hub": self.hub, "mlx_minimax_music3": self.model},
            )
        )
        self.run = self.enter(
            patch.object(music.subprocess, "run", side_effect=self.fake_process)
        )

    def enter(self, context):
        result = context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        return result

    def write_draft(self, prompt="  electric piano  "):
        self.draft.write_text(
            json.dumps({"lyrics": "  [verse]\n雨声  ", "music_prompt": prompt}),
            encoding="utf-8",
        )

    def fake_process(self, command, **kwargs):
        self.assertTrue(kwargs["check"])
        self.assertNotIn("雨声", str(command))
        if command[0] == "ffmpeg":
            source = Path(command[command.index("-i") + 1])
            self.assertEqual(source.read_bytes(), b"stub WAV")
            self.assertEqual(command[command.index("-c:a") + 1], "libmp3lame")
            self.assertNotIn("-t", command)
            Path(command[-1]).write_bytes(b"stub MP3")
            return
        self.assertEqual(command[0], "ffprobe")
        if Path(command[-1]).read_bytes() != b"stub MP3":
            raise subprocess.CalledProcessError(1, command)
        return Mock(stdout=b'{"streams":[{"codec_name":"mp3","duration":"276.1"}]}')

    def test_cli_uses_entire_draft_and_publishes_by_fingerprint(self):
        self.assertEqual(music.main(self.args), 0)
        expected = hashlib.sha256("[verse]\n雨声\nelectric piano".encode()).hexdigest()
        song = self.root / "local-music" / f"{expected}.mp3"
        self.assertEqual(song.read_bytes(), b"stub MP3")
        self.assertEqual(list(song.parent.iterdir()), [song])
        self.hub.snapshot_download.assert_called_once_with(
            repo_id="appautomaton/MiniMax-Music3-MLX",
            revision=music.REVISION,
            token=False,
        )
        self.model.GenerationRequest.assert_called_once_with(
            caption="electric piano",
            lyrics="[verse]\n雨声",
            audio_duration=325.0,
            seed=0,
        )
        self.model.Music3Pipeline.assert_called_once_with("/test/snapshot")
        self.assertNotIn("雨声", self.logs.getvalue())

    def test_reuses_valid_cache_but_rebuilds_bad_cache_or_changed_prompt(self):
        first = music.prepare_song(self.draft)
        self.write_draft("electric piano\n")
        self.assertEqual(music.prepare_song(self.draft), first)
        self.assertEqual(self.hub.snapshot_download.call_count, 1)
        first.write_bytes(b"corrupt")
        self.assertEqual(music.prepare_song(self.draft), first)
        self.assertEqual(first.read_bytes(), b"stub MP3")
        self.write_draft("piano and strings")
        self.assertNotEqual(music.prepare_song(self.draft), first)
        self.assertEqual(self.hub.snapshot_download.call_count, 3)

    def test_cli_requires_draft(self):
        with self.assertRaises(SystemExit) as error:
            music.main([])
        self.assertEqual(error.exception.code, 2)
        self.hub.snapshot_download.assert_not_called()

    def test_invalid_draft_stops_before_download(self):
        for raw in (
            "{",
            "[]",
            "{}",
            '{"lyrics":12}',
            '{"lyrics":"雨","music_prompt":" "}',
        ):
            with self.subTest(raw=raw):
                self.draft.write_text(raw, encoding="utf-8")
                self.assertEqual(music.main(self.args), 1)
        self.hub.snapshot_download.assert_not_called()
        self.run.assert_not_called()

    def test_download_failure_redacts_network_error(self):
        self.hub.snapshot_download.side_effect = OSError("sensitive URL")
        self.assertEqual(music.main(self.args), 1)
        self.assertNotIn("sensitive URL", self.logs.getvalue())
        self.model.Music3Pipeline.assert_not_called()

    def test_model_failure_and_missing_wav_never_publish(self):
        generate = self.model.Music3Pipeline.return_value.generate
        for failure in (RuntimeError("private lyrics"), None):
            generate.side_effect = failure
            self.assertEqual(music.main(self.args), 1)
        self.assertNotIn("private lyrics", self.logs.getvalue())
        self.run.assert_not_called()
        self.assertFalse(list(self.root.rglob("*.mp3")))

    def test_conversion_failure_cleans_partial_files(self):
        self.run.side_effect = subprocess.CalledProcessError(1, ["ffmpeg"])
        self.assertEqual(music.main(self.args), 1)
        self.assertFalse(list(self.root.rglob("*.wav")))
        self.assertFalse(list(self.root.rglob("*.mp3")))

    def test_invalid_audio_is_not_published(self):
        def invalid_probe(command, **kwargs):
            if command[0] == "ffprobe":
                return Mock(stdout=b'{"streams":[{"codec_name":"mp3","duration":"0"}]}')
            return self.fake_process(command, **kwargs)

        self.run.side_effect = invalid_probe
        self.assertEqual(music.main(self.args), 1)
        self.assertFalse(list(self.root.rglob("*.mp3")))

    def test_changed_draft_blocks_launch_without_discarding_song(self):
        def change(request, output):
            self.write_draft("new prompt")
            Path(output).write_bytes(b"stub WAV")

        self.model.Music3Pipeline.return_value.generate.side_effect = change
        self.assertEqual(music.main(self.args), 1)
        self.assertEqual(len(list(self.root.rglob("*.mp3"))), 1)


if __name__ == "__main__":
    unittest.main()
