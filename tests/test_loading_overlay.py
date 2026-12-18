#ao; test_loading_overlay.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib.util
import os
import unittest
from pathlib import Path


_TEM_QT = importlib.util.find_spec("PySide6") is not None


class LoadingOverlaySourceTests(unittest.TestCase):
    def test_signal_is_imported_before_class_definition(self):
        origem = (
            Path(__file__).parents[1]
            / "COMPARTILHADO_"
            / "UTILITARIOS"
            / "loading_overlay.py"
        ).read_text(encoding="utf-8")
        antes_da_classe = origem.split("class LoadingOverlay(QWidget):", 1)[0]

        self.assertIn("    Signal,", antes_da_classe)

    def test_card_is_added_to_centered_layout_and_picker_hides_before_loading(self):
        root = Path(__file__).parents[1]
        overlay = (root / "COMPARTILHADO_" / "UTILITARIOS" / "loading_overlay.py").read_text(
            encoding="utf-8"
        )
        main = (root / "main.py").read_text(encoding="utf-8")
        trecho_transicao = main.split("def _exibir_main", 1)[1].split(
            "def _fechar_picker", 1
        )[0]

        self.assertIn("layout.setAlignment(Qt.AlignmentFlag.AlignCenter)", overlay)
        self.assertIn("layout.addWidget(", overlay)
        self.assertIn("self._card, alignment=Qt.AlignmentFlag.AlignCenter", overlay)
        self.assertLess(
            trecho_transicao.index("main_window.showMaximized()"),
            trecho_transicao.index("overlay.vincular_janela(main_window)"),
        )
        self.assertLess(
            trecho_transicao.index("overlay.vincular_janela(main_window)"),
            trecho_transicao.index("picker.hide()"),
        )


@unittest.skipUnless(_TEM_QT, "PySide6 não está instalado neste ambiente")
class LoadingOverlayInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from PySide6.QtWidgets import QPushButton, QWidget
        from COMPARTILHADO_.UTILITARIOS.loading_overlay import LoadingOverlay

        self.parent = QWidget()
        self.parent.setGeometry(120, 80, 480, 320)
        self.parent.show()
        self.alvo = QPushButton(self.parent)
        self.overlay = LoadingOverlay(self.parent, usar_tema=False)
        self.overlay.show()
        self.app.processEvents()

    def tearDown(self):
        if not self.overlay._fechado:
            self.overlay.fechar()
        self.parent.close()
        self.app.processEvents()

    def test_blocks_mouse_wheel_keyboard_and_shortcuts_for_underlay(self):
        from PySide6.QtCore import QEvent

        tipos = (
            QEvent.Type.MouseButtonPress,
            QEvent.Type.MouseButtonRelease,
            QEvent.Type.MouseButtonDblClick,
            QEvent.Type.Wheel,
            QEvent.Type.KeyPress,
            QEvent.Type.Shortcut,
        )
        for tipo in tipos:
            with self.subTest(tipo=tipo):
                evento = QEvent(tipo)
                self.assertTrue(self.overlay.eventFilter(self.alvo, evento))
                self.assertTrue(evento.isAccepted())

    def test_input_filter_is_removed_after_overlay_closes(self):
        from PySide6.QtCore import QEvent

        self.assertTrue(self.overlay._filtro_ativo)
        self.overlay.fechar()
        evento = QEvent(QEvent.Type.MouseButtonPress)
        self.assertFalse(self.overlay.eventFilter(self.alvo, evento))
        self.assertFalse(self.overlay._filtro_ativo)

    def test_covers_parent_with_dim_backdrop_and_centered_card(self):
        self.assertEqual(
            self.overlay.geometry(),
            self.parent.rect(),
        )
        self.assertFalse(self.overlay.isWindow())
        self.assertEqual(self.overlay._cor_backdrop.alpha(), 175)
        centro_overlay = self.overlay.rect().center()
        centro_cartao = self.overlay._card.geometry().center()
        self.assertLessEqual(abs(centro_overlay.x() - centro_cartao.x()), 1)
        self.assertLessEqual(abs(centro_overlay.y() - centro_cartao.y()), 1)
        self.assertIs(self.overlay.layout().itemAt(0).widget(), self.overlay._card)

    def test_tracks_parent_resize_and_can_reanchor(self):
        from PySide6.QtWidgets import QWidget

        self.parent.resize(520, 360)
        self.app.processEvents()
        self.assertEqual(self.overlay.geometry(), self.parent.rect())

        proxima_janela = QWidget()
        proxima_janela.setGeometry(40, 60, 620, 420)
        proxima_janela.show()
        self.app.processEvents()
        try:
            self.overlay.set_mensagem("Transferindo para a janela principal...")
            self.app.processEvents()
            self.overlay.vincular_janela(proxima_janela)
            self.assertEqual(
                self.overlay.geometry(), proxima_janela.rect()
            )
            self.assertIs(self.overlay.parentWidget(), proxima_janela)
            self.assertEqual(
                self.overlay._label.text(),
                "Transferindo para a janela principal...",
            )
        finally:
            proxima_janela.close()

    def test_input_blocking_is_limited_to_the_parent_window(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QWidget

        outra_janela = QWidget()
        outro_botao = QWidget(outra_janela)
        evento_bloqueado = QEvent(QEvent.Type.MouseButtonPress)
        evento_livre = QEvent(QEvent.Type.MouseButtonPress)
        try:
            self.assertTrue(
                self.overlay.eventFilter(self.alvo, evento_bloqueado)
            )
            self.assertTrue(evento_bloqueado.isAccepted())
            self.assertFalse(
                self.overlay.eventFilter(outro_botao, evento_livre)
            )
        finally:
            outra_janela.close()

    def test_fade_keeps_input_blocked_until_its_end(self):
        from PySide6.QtTest import QTest
        from PySide6.QtCore import QEvent

        self.overlay.fechar_suave(30)
        self.assertTrue(self.overlay._filtro_ativo)
        self.assertTrue(
            self.overlay.eventFilter(
                self.alvo, QEvent(QEvent.Type.KeyPress)
            )
        )
        QTest.qWait(80)
        self.assertTrue(self.overlay._fechado)
        self.assertFalse(self.overlay._filtro_ativo)


if __name__ == "__main__":
    unittest.main()
