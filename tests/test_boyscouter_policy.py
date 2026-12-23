"""Static contract tests for the decision table read by Boyscouter."""
from pathlib import Path
import unittest

BOT = Path(__file__).resolve().parents[1] / "bots" / "boyscouter"


class BoyscouterPolicy(unittest.TestCase):
    def test_acceptance_pairs(self):
        rows = [line.strip("|").split("|") for line in
                (BOT / "cleanup.common.md").read_text().splitlines()
                if line.startswith("| ") and not line.startswith("| Síntoma")]
        expected = {
            "Enlace interno": ("E2", "ancla", "falta el destino"),
            "Pin": ("E2", "sin sobrescrituras", "flotante"),
            "Paquete instalado": ("E3", "versión requerida", "otro host"),
            "TLS": ("E4", "cadena", "sin validación"),
            "Recurrencia": ("E4", "sin recaídas", "éxito aislado"),
        }
        self.assertEqual(len(rows), len(expected))
        for row in rows:
            name, level, positive, negative = map(str.strip, row)
            with self.subTest(name=name):
                minimum, good, bad = expected.pop(name)
                self.assertEqual(level, minimum)
                self.assertIn(good, positive)
                self.assertIn(bad, negative)
                self.assertNotIn(bad, positive)
        self.assertFalse(expected)

    def test_thematic_default(self):
        soul = (BOT / "SOUL.common.md").read_text()
        incremental = (BOT / "incremental.common.md").read_text()
        self.assertIn("una decisión temática por turno", soul)
        for rule in ("todos los hallazgos relacionados", "vista autorizada",
                     "una sola clave", "hasta tres claves compatibles",
                     "pendientes del tema", "Ninguna opción autoriza L2"):
            self.assertIn(rule, incremental)

    def test_scope_and_authority(self):
        soul = (BOT / "SOUL.common.md").read_text()
        batches = (BOT / "batches.common.md").read_text()
        self.assertNotIn("por resolución para E4", soul)
        for rule in ("cambios ajenos permite reutilizar", "una dependencia o el contexto",
                     "Git por sí solo nunca renueva telemetría", "no definen identidad",
                     "Una ausencia no acredita resolución", "Nunca archives"):
            self.assertIn(rule, soul)
        for rule in ("hasta tres claves", "aprobación explícita", "aprobar un subconjunto",
                     "claves omitidas quedan sin autorización", "Boyscouter solo informa"):
            self.assertIn(rule, batches)


class FreshnessContract(unittest.TestCase):
    """Synthetic reference calculations, without invoking the bot or backlog."""

    def setUp(self):
        import json
        self.rules = json.loads((BOT / "freshness.json").read_text())

    def status(self, category, seconds, *, changed=False, expiry=None, local=None):
        rule = (local or {}).get(category, self.rules.get(category))
        if seconds is None or seconds < 0:
            return "unknown"
        if rule == "historico":
            return "past"
        if rule != "hasta_cambio" and (type(rule) is not int or rule <= 0):
            return "unknown"
        if changed or (expiry is not None and seconds >= expiry):
            return "expired"
        if rule == "hasta_cambio" or seconds < rule * 60:
            return "current"
        return "expired"

    def test_exact_boundaries(self):
        for key, seconds in {"paquetes_instalados": 86400, "configuracion_infra": 86400,
                             "candidatos_apt": 43200, "servicios": 3600,
                             "alertas": 900}.items():
            with self.subTest(category=key):
                self.assertEqual(self.status(key, seconds - 1), "current")
                self.assertEqual(self.status(key, seconds), "expired")
                self.assertEqual(self.status(key, seconds + 1), "expired")
                self.assertEqual(self.status(key, 1, changed=True), "expired")

    def test_context_and_history(self):
        for key in ("archivos_documentos", "aceptacion"):
            self.assertEqual(self.status(key, 10**8), "current")
            self.assertEqual(self.status(key, 1, changed=True), "expired")
        self.assertEqual(self.status("aceptacion", 120, expiry=120), "expired")
        self.assertEqual(self.status("incidentes_historicos", 10**8, changed=True), "past")

    def test_local_override_and_unknowns(self):
        self.assertEqual(self.status("servicios", 1800, local={"servicios": 30}), "expired")
        self.assertEqual(self.status("servicios", 1800), "current")
        for value in (0, -1, True, None, "30"):
            self.assertEqual(self.status("alertas", 1, local={"alertas": value}), "unknown")
        for age in (-1, None):
            self.assertEqual(self.status("alertas", age), "unknown")

    def test_instructions(self):
        soul = (BOT / "SOUL.common.md").read_text()
        for term in ("freshness.json", "última situación conocida", "necesidad de revalidar",
                     "Al instante exacto del límite ya ha caducado"):
            self.assertIn(term, soul)
        batches = (BOT / "batches.common.md").read_text()
        for label in ("Limpiar ahora", "Verificar para cerrar", "Resolver", "Pendiente de investigación"):
            self.assertEqual(batches.count(f"**{label}**"), 1)
        self.assertIn("el caso sigue inconcluso", batches)
