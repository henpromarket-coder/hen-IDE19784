#ao; test_sac_profiles.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from _NUCLEO_.APP.motor_loader import CATALOGO_MOTORES, MotorLoader


class SACProfileTests(unittest.TestCase):
    def test_sac_is_optional_and_has_no_required_engine_dependencies(self):
        self.assertEqual(CATALOGO_MOTORES["SAC"].dependencias, ())
        sac_only = MotorLoader(perfil="sac_only", argv=[], ambiente={})
        self.assertEqual(
            {name for name in CATALOGO_MOTORES if sac_only.motor_ativo(name)},
            {"SAC", "TRADUTOR"},
        )

    def test_editor_sac_enables_requested_engines_and_default_translator(self):
        loader = MotorLoader(perfil="editor_sac", argv=[], ambiente={})
        self.assertEqual(
            {name for name in CATALOGO_MOTORES if loader.motor_ativo(name)},
            {"EDITORES", "SAC", "TRADUTOR"},
        )


if __name__ == "__main__":
    unittest.main()
