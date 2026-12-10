#!/usr/bin/env python3
"""Tests de structure pour telegram-to-agent — valide le README et la cohérence du projet."""
import os
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).parent


class TestReadme(unittest.TestCase):
    def setUp(self):
        self.readme = (REPO / "README.md").read_text(encoding="utf-8")

    def test_readme_existe_non_vide(self):
        self.assertGreater(len(self.readme), 500)

    def test_titre_present(self):
        self.assertIn("# telegram-to-agent", self.readme)

    def test_fichiers_documentes_existent_ou_sont_prevus(self):
        """Les fichiers mentionnés dans le tableau 'Contenu du repo' doivent être listés."""
        for fichier in ["telegram_orders.py", "nightly_orders.py",
                        "telegram-orders.service", "nightly-orders.service"]:
            self.assertIn(fichier, self.readme,
                          f"{fichier} devrait être documenté dans le README")

    def test_section_installation(self):
        self.assertIn("## Installation", self.readme)

    def test_prerequis_python(self):
        self.assertRegex(self.readme, r"Python 3\.\d+")

    def test_aucun_secret_en_dur(self):
        """Pas de token Telegram en dur dans le README."""
        self.assertNotRegex(self.readme, r"\d{9,}:[A-Za-z0-9_-]{30,}")


if __name__ == "__main__":
    unittest.main()
