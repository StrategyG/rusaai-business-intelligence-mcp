"""Contract test konsolidasi: scoped loading 6 layar Pilot Seller."""

import unittest

from rusaai_bi_mcp.pilot_scopes import PILOT_SCREENS, pilot_tool_names, tools_for_screen
from rusaai_bi_mcp.registry import ALL_NAMES, get_tool


class PilotScopesTest(unittest.TestCase):
    def test_six_screens_each_five_to_eight_tools(self):
        self.assertEqual(len(PILOT_SCREENS), 6)
        for screen, tools in PILOT_SCREENS.items():
            self.assertGreaterEqual(len(tools), 5, screen)
            self.assertLessEqual(len(tools), 8, screen)
            self.assertEqual(len(set(tools)), len(tools), screen)

    def test_every_scoped_tool_registered_with_schema(self):
        for name in pilot_tool_names():
            tool = get_tool(name)
            self.assertIsNotNone(tool, name)
            self.assertEqual(tool.input_schema.get("type"), "object", name)
            self.assertFalse(tool.input_schema.get("additionalProperties", True), name)

    def test_pilot_subset_smaller_than_full_registry(self):
        self.assertLess(len(pilot_tool_names()), len(ALL_NAMES))
        self.assertLessEqual(len(pilot_tool_names()), 40)

    def test_unknown_screen_rejected(self):
        with self.assertRaises(ValueError):
            tools_for_screen("enterprise_20_divisi")


if __name__ == "__main__":
    unittest.main()
