#ao; test_versionamento_centralizado.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import os
import subprocess
import tempfile
import unittest

from COMPARTILHADO_.versionamento import (
    comparar_versoes,
    gravar_versao,
    incrementar_versao,
    normalizar_versao,
    obter_versao_atual,
    obter_proxima_versao,
    preparar_versao_commit,
)


class TestVersionamentoCentralizado(unittest.TestCase):
    def setUp(self):
        self._temporario = tempfile.TemporaryDirectory()
        self.raiz = self._temporario.name
        self._git("init", "-q")
        self._git("config", "user.name", "Test User")
        self._git("config", "user.email", "test@example.invalid")

    def tearDown(self):
        self._temporario.cleanup()

    def _git(self, *argumentos):
        return subprocess.run(
            ["git", *argumentos],
            cwd=self.raiz,
            check=True,
            capture_output=True,
            text=True,
        )

    def _commit(self, mensagem, nome="arquivo.txt", conteudo="conteudo"):
        with open(os.path.join(self.raiz, nome), "w", encoding="utf-8") as arquivo:
            arquivo.write(conteudo)
        self._git("add", nome)
        self._git("commit", "-m", mensagem, "-q")

    def test_uses_highest_semver_and_syncs_file_without_creating_commit(self):
        with open(os.path.join(self.raiz, "VERSION"), "w", encoding="utf-8") as arquivo:
            arquivo.write("v1.2.3\n")
        self._git("add", "VERSION")
        self._git("commit", "-m", "initial", "-q")
        self._git("tag", "-a", "v1.7.0", "-m", "release")
        self._commit("release: v1.9.0")
        self._git("tag", "v99.0")

        antes = self._git("rev-list", "--count", "HEAD").stdout.strip()
        versao = obter_versao_atual(self.raiz)
        depois = self._git("rev-list", "--count", "HEAD").stdout.strip()

        self.assertEqual(versao, "v1.9.0")
        with open(
            os.path.join(self.raiz, "VERSION"),
            encoding="utf-8",
        ) as arquivo:
            self.assertEqual(arquivo.read().strip(), "v1.9.0")
        self.assertEqual(antes, depois)
        self.assertEqual(
            self._git("status", "--porcelain").stdout.strip(),
            "M VERSION",
        )

    def test_semver_comparison_handles_prerelease_and_build_metadata(self):
        self.assertGreater(comparar_versoes("v1.2.0", "v1.2.0-rc.9"), 0)
        self.assertGreater(comparar_versoes("v1.2.0-rc.10", "v1.2.0-rc.2"), 0)
        self.assertEqual(
            comparar_versoes("v1.2.0+build.1", "1.2.0+build.2"),
            0,
        )
        self.assertEqual(normalizar_versao("1.2.3-rc.1+build.2"), "v1.2.3-rc.1+build.2")

    def test_next_commit_version_uses_reconciled_version(self):
        with open(os.path.join(self.raiz, "VERSION"), "w", encoding="utf-8") as arquivo:
            arquivo.write("v0.8.0\n")
        self._git("add", "VERSION")
        self._git("commit", "-m", "initial", "-q")
        self._git("tag", "-a", "v1.4.0", "-m", "release")

        atual, proxima = preparar_versao_commit(self.raiz)

        self.assertEqual((atual, proxima), ("v1.4.0", "v1.4.1"))
        self.assertEqual(obter_versao_atual(self.raiz), "v1.4.1")
        self.assertEqual(obter_proxima_versao(self.raiz), "v1.4.2")

    def test_invalid_versions_are_ignored_or_rejected(self):
        self.assertEqual(normalizar_versao("v01.2.3"), "")
        self.assertEqual(incrementar_versao("not-a-version"), "")
        with self.assertRaises(ValueError):
            gravar_versao(self.raiz, "v1.02.3")


if __name__ == "__main__":
    unittest.main()
