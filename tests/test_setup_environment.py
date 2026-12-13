import hashlib
import importlib.util
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile


MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts/setup_environment.py"
SPEC = importlib.util.spec_from_file_location("setup_environment", MODULE_PATH)
setup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(setup)


class SetupEnvironmentTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.tools = Path(directory.name)

    def archive(self, entry, content):
        cache = self.tools / "downloads"
        cache.mkdir(exist_ok=True)
        archive = cache / "sample.zip"
        with ZipFile(archive, "w") as bundle:
            bundle.writestr(entry, content)
        return {"filename": archive.name, "destination": "sample", "url": "https://example.invalid/tool.zip",
                "sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}

    def test_reuses_verified_archive_without_network_or_overwriting_installation(self):
        asset = self.archive("LICENSE", "upstream license")
        with patch.object(setup, "urlopen") as network:
            setup.install_archive(asset, self.tools)
            (self.tools / "sample/user-file").write_text("keep")
            setup.install_archive(asset, self.tools)
        network.assert_not_called()
        self.assertEqual((self.tools / "sample/LICENSE").read_text(), "upstream license")
        self.assertEqual((self.tools / "sample/user-file").read_text(), "keep")

    def test_rejects_corrupted_cached_download_before_extraction(self):
        asset = self.archive("tool.exe", "correct file")
        (self.tools / "downloads/sample.zip").write_bytes(b"corrupt")
        with patch.object(setup, "urlopen") as network, self.assertRaisesRegex(ValueError, "Checksum mismatch"):
            setup.install_archive(asset, self.tools)
        network.assert_not_called()
        self.assertFalse((self.tools / "sample").exists())

    def test_rejects_archive_traversal_without_writing_outside_installation(self):
        asset = self.archive("../escaped.txt", "do not extract")
        with self.assertRaisesRegex(ValueError, "Archive path escapes"):
            setup.install_archive(asset, self.tools)
        self.assertFalse((self.tools / "sample").exists())
        self.assertFalse(list(self.tools.rglob("escaped.txt")))

    def test_preserves_an_unmanaged_existing_tool_directory(self):
        asset = self.archive("tool.exe", "new file")
        (self.tools / "sample").mkdir()
        original = self.tools / "sample/settings.ini"
        original.write_text("personal settings")
        with self.assertRaisesRegex(ValueError, "Unmanaged/different installation"):
            setup.install_archive(asset, self.tools)
        self.assertEqual(original.read_text(), "personal settings")

    def test_strips_only_the_single_archive_root(self):
        asset = self.archive("versioned-root/src/unity.c", "source")
        asset["strip_root"] = True
        setup.install_archive(asset, self.tools)
        self.assertEqual((self.tools / "sample/src/unity.c").read_text(), "source")

    def test_environment_uses_project_paths_and_discards_host_python_overrides(self):
        state = {"profile": "core", "browser": "C:/browser.exe", "path": [".tools/quarto/bin"]}
        with patch.dict(os.environ, {"PYTHONPATH": "C:/old-packages", "PYTHONHOME": "C:/old-python"}):
            env = setup.environment(state)
        self.assertNotIn("PYTHONPATH", env)
        self.assertNotIn("PYTHONHOME", env)
        self.assertTrue(env["PATH"].startswith(str(setup.ROOT / ".venv/Scripts")))
        self.assertEqual(env["ORT_DISABLE_TELEMETRY"], "1")
        self.assertEqual(env["HF_HUB_DISABLE_TELEMETRY"], "1")

    def test_refuses_an_existing_python_environment_before_download_or_sync(self):
        project = self.tools / "project"
        project.mkdir()
        venv = project / ".venv"
        venv.mkdir()
        sentinel = venv / "existing-project-package.txt"
        sentinel.write_text("keep my package", encoding="utf-8")
        with patch.object(setup, "ROOT", project), patch.object(setup, "TOOLS", project / ".tools"), \
                patch.object(setup, "install_archive") as install, patch.object(setup, "run") as run:
            with self.assertRaisesRegex(ValueError, "not managed by this setup"):
                setup.prepare("core", "wasi")
        install.assert_not_called()
        run.assert_not_called()
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep my package")

    def test_rejects_a_different_environment_owner_and_accepts_its_own_marker(self):
        marker = self.tools / ".ai-workflow-managed.json"
        marker.write_text(json.dumps({"owner": "another-tool", "schema": 1}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "not managed by this setup"):
            setup.check_environment_ownership(self.tools)
        marker.write_text(json.dumps(setup.OWNER), encoding="utf-8")
        setup.check_environment_ownership(self.tools)


if __name__ == "__main__":
    unittest.main()
