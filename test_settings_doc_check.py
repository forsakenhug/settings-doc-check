import unittest

from settings_doc_check import compare, table_names

SOURCE = """
raise AssertionError("never execute source")
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DEMO_", env_file=".env", extra="ignore")
    timeout: int = Field(default=5, ge=1)
    zone: str = "utc"
    tags: ClassVar[list[str]] = []
"""
DOC = "### Configuration\n| Setting | Description |\n| --- | --- |\n"


class SettingsDocTest(unittest.TestCase):
    def test_missing_is_reported_separately(self):
        result = compare(SOURCE, "export DEMO_ZONE=abc\n", DOC + "| DEMO_TIMEOUT | Time |")
        self.assertEqual(result["env_example"]["missing"], ["DEMO_TIMEOUT"])
        self.assertEqual(result["readme"]["missing"], ["DEMO_ZONE"])

    def test_extra_prefix_and_values(self):
        sample = "DEMO_ZONE=private-value\nDEMO_TIMEOUT=5\nDEMO_OLD=unused\nOTHER_DEP=unused"
        result = compare(SOURCE, sample, DOC + "| DEMO_ZONE | Z |\n| DEMO_TIMEOUT | T |")
        self.assertEqual(result["env_example"]["extra"], ["DEMO_OLD"])
        self.assertNotIn("private-value", str(result))

    def test_ignores_fences_and_other_sections(self):
        docs = "~~~~md\n" + DOC + "| DEMO_ZONE | Z |\n~~~~\n" + DOC
        docs += "| DEMO_TIMEOUT | T |\n## Other\n| DEMO_OVER | O |"
        self.assertEqual(table_names(docs, "Configuration"), {"Setting", "DEMO_TIMEOUT"})

    def test_dynamic_or_aliased_settings_not_silently_accepted(self):
        for value in ['Field(alias="OTHER")', 'Field(validation_alias="OTHER")']:
            with self.assertRaises(ValueError):
                compare(SOURCE.replace('Field(default=5, ge=1)', value), "", DOC)
        with self.assertRaises(ValueError):
            compare(SOURCE.replace('"DEMO_"', 'PREFIX'), "", DOC)

    def test_missing_markdown_section_is_not_a_pass(self):
        with self.assertRaises(ValueError):
            compare(SOURCE, "", "Not a table.")

    def test_all_names_present(self):
        docs = DOC + "| `DEMO_ZONE` | Z |\n| DEMO_TIMEOUT | T |"
        result = compare(SOURCE, "DEMO_TIMEOUT=5\nDEMO_ZONE=abc\n", docs)
        self.assertEqual(result, {"env_example": {"missing": [], "extra": []},
                                  "readme": {"missing": [], "extra": []}})
