#ao; test_external_release_repository.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import tempfile
import unittest
from pathlib import Path

from _NUCLEO_.contratos import GitCommandResult
from _MOTORES_.EXECUTAVEL.release.repositorio_externo import (
    preparar_repositorio_release_externo,
)


class _FakeHost:
    def __init__(self, *, repository_exists=False, origin="", refs=""):
        self.repository_exists = repository_exists
        self.origin = origin
        self.refs = refs
        self.readme_tracked = False
        self.calls = []
        self.readme_staged = False
        self.committed = False
        self.pushed = False

    def git_has_repository(self, _path):
        return self.repository_exists

    def run_git(self, args, path, authenticated=False):
        args = list(args)
        self.calls.append((args, path, authenticated))
        if args[:2] == ["ls-remote", "--heads"]:
            return GitCommandResult(True, self.refs, "")
        if args[:3] == ["init", "-b", "main"]:
            self.repository_exists = True
            return GitCommandResult(True, "Initialized", "")
        if args[:3] == ["remote", "get-url", "origin"]:
            if self.origin:
                return GitCommandResult(True, self.origin, "")
            return GitCommandResult(False, "", "origin ausente")
        if args[:2] == ["remote", "add"]:
            self.origin = args[3]
            return GitCommandResult(True, "", "")
        if args[:3] == ["ls-files", "--error-unmatch", "README.md"]:
            if self.readme_tracked:
                return GitCommandResult(True, "README.md", "")
            return GitCommandResult(False, "", "arquivo não rastreado")
        if args[:2] == ["status", "--porcelain"]:
            return GitCommandResult(
                True,
                "?? README.md" if not self.readme_tracked else "",
                "",
            )
        if args[:2] == ["add", "--"]:
            self.readme_staged = True
            return GitCommandResult(True, "", "")
        if args[:2] == ["config", "user.name"] or args[:2] == [
            "config",
            "user.email",
        ]:
            return GitCommandResult(True, "", "")
        if args[:2] == ["commit", "--only"]:
            self.committed = True
            self.readme_tracked = True
            return GitCommandResult(True, "committed", "")
        if args[:2] == ["branch", "--show-current"]:
            return GitCommandResult(True, "main", "")
        if args[:2] == ["push", "-u"]:
            self.pushed = True
            return GitCommandResult(True, "pushed", "")
        if args[:2] == ["clone", "https://github.com/hen/public-app.git"]:
            self.repository_exists = True
            self.origin = "https://github.com/hen/public-app.git"
            self.readme_tracked = True
            return GitCommandResult(True, "cloned", "")
        return GitCommandResult(True, "", "")


class ExternalReleaseRepositoryTests(unittest.TestCase):
    def _metadata(self):
        return {
            "owner": "hen",
            "name": "public-app",
            "clone_url": "https://github.com/hen/public-app.git",
            "private": False,
        }

    def test_initializes_sibling_and_only_copies_root_readme(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "private-code"
            project.mkdir()
            (project / "README.md").write_text("Private project docs\n", encoding="utf-8")
            (project / "secret.py").write_text("secret code\n", encoding="utf-8")
            host = _FakeHost()

            result = preparar_repositorio_release_externo(
                str(project),
                "public-app",
                self._metadata(),
                host,
            )

            sibling = Path(result)
            self.assertEqual(sibling, project.parent / "public-app-release")
            self.assertEqual(
                (sibling / "README.md").read_text(encoding="utf-8"),
                "Private project docs\n",
            )
            self.assertFalse((sibling / "secret.py").exists())
            self.assertTrue(host.committed)
            self.assertTrue(host.pushed)
            self.assertIn(
                (
                    ["push", "-u", "origin", "main"],
                    str(sibling),
                    True,
                ),
                host.calls,
            )

    def test_existing_different_origin_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "private-code"
            project.mkdir()
            sibling = project.parent / "public-app-release"
            sibling.mkdir()
            (sibling / "README.md").write_text("keep this\n", encoding="utf-8")
            host = _FakeHost(
                repository_exists=True,
                origin="https://github.com/other/other.git",
            )

            with self.assertRaisesRegex(RuntimeError, "outro origin"):
                preparar_repositorio_release_externo(
                    str(project),
                    "public-app",
                    self._metadata(),
                    host,
                )

            self.assertEqual(
                (sibling / "README.md").read_text(encoding="utf-8"),
                "keep this\n",
            )
            self.assertFalse(any(call[0][:2] == ["remote", "add"] for call in host.calls))

    def test_existing_remote_history_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "private-code"
            project.mkdir()
            sibling = project.parent / "public-app-release"
            sibling.mkdir()
            (sibling / "notes.txt").write_text("local file\n", encoding="utf-8")
            host = _FakeHost(refs="abc123\trefs/heads/main\n")

            with self.assertRaisesRegex(RuntimeError, "já tem histórico"):
                preparar_repositorio_release_externo(
                    str(project),
                    "public-app",
                    self._metadata(),
                    host,
                )

            self.assertTrue((sibling / "notes.txt").is_file())
            self.assertFalse(host.pushed)


if __name__ == "__main__":
    unittest.main()
