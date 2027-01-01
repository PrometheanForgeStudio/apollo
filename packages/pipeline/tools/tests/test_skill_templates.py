import unittest

from apollo_games.skill_templates import SKILL_TEMPLATES
from muse import workflow_library


class SkillTemplateTest(unittest.TestCase):
    def test_each_is_a_graph_whose_agent_step_names_its_skills(self):
        for name in SKILL_TEMPLATES:
            with self.subTest(name):
                [node] = workflow_library.build(name)["nodes"]
                self.assertEqual(node["type"], "agent.run")
                self.assertTrue(node["params"]["skills"])


if __name__ == "__main__":
    unittest.main()
