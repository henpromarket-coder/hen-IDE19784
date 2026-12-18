#ao; test_browser_startpage.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from _MOTORES_.NAVEGADOR.startpage import gerar_pagina_inicial


class BrowserStartPageTests(unittest.TestCase):
    def test_normal_page_shows_favorites_and_recent_pages_without_search(self):
        page = gerar_pagina_inicial(
            [{"url": "https://saved.example", "title": "Saved"}],
            [{"url": "https://recent.example", "title": "Recent"}],
        )

        self.assertIn("Saved", page)
        self.assertIn("Recent", page)
        self.assertNotIn("<form", page.lower())
        self.assertNotIn("google.", page.lower())

    def test_private_page_keeps_favorites_but_omits_recent_history(self):
        page = gerar_pagina_inicial(
            [{"url": "https://saved.example", "title": "Saved"}],
            [{"url": "https://recent.example", "title": "PrivateRecent"}],
            anonima=True,
        )

        self.assertIn("Saved", page)
        self.assertNotIn("PrivateRecent", page)
        self.assertIn("não salva histórico", page)

    def test_page_escapes_saved_titles_and_drops_non_http_links(self):
        page = gerar_pagina_inicial(
            [
                {"url": "https://example.com", "title": "<script>alert(1)</script>"},
                {"url": "javascript:alert(1)", "title": "Unsafe"},
            ],
            [],
        )

        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("Unsafe", page)


if __name__ == "__main__":
    unittest.main()
