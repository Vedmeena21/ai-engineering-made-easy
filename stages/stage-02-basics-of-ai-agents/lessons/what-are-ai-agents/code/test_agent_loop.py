# Written for this repo. Ideas from: Anthropic Building effective agents, OpenAI practical guide to building agents, ReAct (Yao et al. 2022), Stanford CS329Z lectures.
import unittest

from agent_loop import (ScriptedModel, act, agent_loop, compute_refund,
                        fixed_workflow, good_agent_script, plain_call)


class AgentLoopTests(unittest.TestCase):
    def test_workflow_gives_right_refund(self):
        self.assertEqual(compute_refund(64.0, 9), 64.0)
        self.assertEqual(compute_refund(90.0, 30), 45.0)
        self.assertEqual(compute_refund(90.0, 50), 0.0)
        self.assertIn("64.00", fixed_workflow(1042))

    def test_plain_call_cannot_know_the_order(self):
        reply = plain_call(ScriptedModel([{"answer": "I cannot see order 1042."}]))
        self.assertNotIn("64", reply)

    def test_agent_reaches_same_answer(self):
        result = agent_loop(ScriptedModel(good_agent_script()), verbose=False)
        self.assertEqual(result["stop"], "finished")
        self.assertIn("64.00", result["answer"])
        self.assertEqual(result["steps"], 3)

    def test_step_cap(self):
        moves = [{"thought": "next", "action": "lookup_order", "args": {"order_id": n}}
                 for n in range(2000, 2010)]
        result = agent_loop(ScriptedModel(moves), max_steps=4, verbose=False)
        self.assertEqual((result["stop"], result["steps"]), ("step_cap", 4))

    def test_repeat_guard(self):
        move = {"thought": "again", "action": "lookup_order", "args": {"order_id": 1042}}
        result = agent_loop(ScriptedModel([move]), max_steps=10, verbose=False)
        self.assertEqual((result["stop"], result["steps"]), ("repeat_guard", 2))

    def test_unknown_tool_does_not_crash(self):
        self.assertIn("unknown tool", act("delete_everything", {}))
        moves = [{"thought": "try", "action": "fly", "args": {}},
                 {"thought": "done", "action": "finish", "args": {"answer": "sorry"}}]
        self.assertEqual(agent_loop(ScriptedModel(moves), verbose=False)["stop"], "finished")


if __name__ == "__main__":
    unittest.main()
