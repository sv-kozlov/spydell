"""The installed-server probe must reject a mixed cutover."""

import unittest
from evals import check_codex_mcp as probe


class Consumers(unittest.TestCase):
    def test_consumer_cutover(self):
        names = {"ask", "execute", "test_run", "show_interview"}
        self.assertEqual(probe.REQUIRED, names)
        probe.check_inventory(dict.fromkeys(names))
        for tools in [
            names | {"config_check"},
            names - {"ask"},
            (names - {"test_run"}) | {"test_query"},
        ]:
            with self.assertRaises(ValueError):
                probe.check_inventory(dict.fromkeys(tools))

    def test_compact_probe(self):
        self.assertEqual(
            probe.operation("config.check"),
            {"operation": "config.check", "arguments": {}},
        )
        self.assertEqual(
            probe.operation("next", change="records"),
            {"operation": "next", "arguments": {"change": "records"}},
        )
