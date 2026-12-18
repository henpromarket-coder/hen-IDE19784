#ao; test_diagnostico_workers_compat.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest
from unittest.mock import patch

from COMPARTILHADO_.THREAD import diagnostico_workers as diagnosticos


class DiagnosticoWorkersCompatTests(unittest.TestCase):
    def test_ia_compatibility_facade_is_exported(self):
        facade = diagnosticos.diagnostico_workers
        for method in (
            "novo_turno",
            "nova_task",
            "bind",
            "event",
            "start_requested",
            "finished",
            "destroyed",
            "run_enter",
            "run_exit",
            "result",
            "error",
            "cancel",
        ):
            with self.subTest(method=method):
                self.assertTrue(callable(getattr(facade, method, None)))

    def test_new_task_forwards_context_to_core_diagnostics(self):
        facade = diagnosticos.diagnostico_workers
        with (
            patch.object(diagnosticos, "new_task", return_value="IA-0001") as create,
            patch.object(diagnosticos, "event") as record,
        ):
            task = facade.nova_task(
                "IA", turn_id="TURN-0001", pipeline_stage="IA"
            )

        self.assertEqual(task, "IA-0001")
        create.assert_called_once_with("IA")
        record.assert_called_once_with(
            "TASK_CONTEXT",
            "IA",
            "IA-0001",
            turn_id="TURN-0001",
            pipeline_stage="IA",
        )


if __name__ == "__main__":
    unittest.main()
