#ao; test_main_window_registry.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from _NUCLEO_.APP.window_registry import (
    desregistrar_janela,
    janelas_ativas,
    registrar_janela,
)


class _Signal:
    def __init__(self):
        self.handlers = []

    def connect(self, callback):
        self.handlers.append(callback)


class _App:
    def __init__(self):
        self.quit_on_last_window_closed = True

    def setQuitOnLastWindowClosed(self, value):
        self.quit_on_last_window_closed = value


class _Window:
    def __init__(self, name):
        self.name = name
        self.destroyed = _Signal()


class MainWindowRegistryTests(unittest.TestCase):
    def test_closing_one_window_keeps_other_windows_registered(self):
        app = _App()
        first = _Window("first")
        second = _Window("second")
        third = _Window("third")

        registrar_janela(app, first)
        registrar_janela(app, second)
        registrar_janela(app, third)

        self.assertFalse(app.quit_on_last_window_closed)
        self.assertEqual(janelas_ativas(app), (first, second, third))

        restantes = desregistrar_janela(app, first)
        self.assertEqual(restantes, (second, third))
        self.assertEqual(janelas_ativas(app), (second, third))

        restantes = desregistrar_janela(app, second)
        self.assertEqual(restantes, (third,))
        self.assertEqual(janelas_ativas(app), (third,))

        self.assertEqual(desregistrar_janela(app, third), ())
        self.assertEqual(janelas_ativas(app), ())

    def test_destroyed_signal_removes_window_and_registration_is_idempotent(self):
        app = _App()
        window = _Window("window")

        registrar_janela(app, window)
        registrar_janela(app, window)
        self.assertEqual(janelas_ativas(app), (window,))
        self.assertEqual(len(window.destroyed.handlers), 1)

        for callback in tuple(window.destroyed.handlers):
            callback()
        self.assertEqual(janelas_ativas(app), ())


if __name__ == "__main__":
    unittest.main()
