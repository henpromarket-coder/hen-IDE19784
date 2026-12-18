#ao; test_browser_address.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from _NUCLEO_.APP.browser_address import (
    navegador_endereco_confirmado,
    resolve_browser_address,
)


class BrowserAddressTests(unittest.TestCase):
    def test_http_urls_and_domains_are_normalized(self):
        self.assertEqual(
            resolve_browser_address("https://example.com/path"),
            "https://example.com/path",
        )
        self.assertEqual(
            resolve_browser_address("example.com/path"),
            "https://example.com/path",
        )
        self.assertEqual(
            resolve_browser_address("localhost:8000"),
            "http://localhost:8000",
        )

    def test_double_slash_forces_browser_routing(self):
        self.assertEqual(
            navegador_endereco_confirmado("//example.com"),
            "https://example.com",
        )
        self.assertEqual(
            navegador_endereco_confirmado("//github.com/user/repo"),
            "https://github.com/user/repo",
        )
        self.assertEqual(
            navegador_endereco_confirmado("//localhost:8000"),
            "http://localhost:8000",
        )
        self.assertEqual(
            navegador_endereco_confirmado("//google"),
            "https://www.google.com/search?q=google",
        )
        self.assertEqual(
            resolve_browser_address(
                "//python pyqt6", "DuckDuckGo"
            ),
            "https://duckduckgo.com/?q=python+pyqt6",
        )

    def test_free_text_search_uses_each_supported_provider(self):
        for provider, expected in (
            ("Google", "https://www.google.com/search?q=hen+ide"),
            ("DuckDuckGo", "https://duckduckgo.com/?q=hen+ide"),
            ("Brave", "https://search.brave.com/search?q=hen+ide"),
            ("Bing", "https://www.bing.com/search?q=hen+ide"),
        ):
            with self.subTest(provider=provider):
                self.assertEqual(
                    resolve_browser_address(
                        "hen ide", provider, search_if_invalid=True
                    ),
                    expected,
                )

    def test_barra_central_recognizes_http_urls_and_local_addresses(self):
        for value, expected in (
            ("http://localhost:8000/docs", "http://localhost:8000/docs"),
            ("https://example.com/docs", "https://example.com/docs"),
            ("example.com/docs", "https://example.com/docs"),
            ("localhost:3000", "http://localhost:3000"),
        ):
            with self.subTest(value=value):
                self.assertEqual(
                    navegador_endereco_confirmado(value),
                    expected,
                )

    def test_editor_prefixes_and_plain_text_are_not_browser_addresses(self):
        for value in (
            "@universal", "*arquivo", ":42", "#marcação", ">cmd", "texto",
            "main.py",
        ):
            with self.subTest(value=value):
                self.assertIsNone(navegador_endereco_confirmado(value))

    def test_unsafe_schemes_credentials_and_bad_ports_are_rejected(self):
        for value in (
            "javascript://alert(1)",
            "file:///etc/passwd",
            "https://user:pass@example.com",
            "example.com:70000",
            "palavras de busca",
        ):
            with self.subTest(value=value):
                self.assertIsNone(resolve_browser_address(value))


if __name__ == "__main__":
    unittest.main()

