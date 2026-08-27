"""Verify that the real-time framework documentation tools are wired correctly.

This exercises the exact production registration path used by cmbagent:

  1. the ``denario.framework_docs`` module (imported by cmbagent's
     ``register_framework_docs_tools``) exists and works in-process;
  2. ``register_framework_docs_tools`` attaches both tools to the intended
     tool-calling agents (planner, plan_reviewer, controller, researcher);
  3. the engineer is intentionally NOT given the tools (it must emit code only);
  4. an agent can actually CALL a registered tool and get real POSEIDON docs.

Run with:  python coai-denario/tests/test_framework_docs_tools.py
(or via pytest -- each ``test_*`` function asserts independently).
"""

from __future__ import annotations

import logging

# Silence noisy autogen "API key not valid" warnings: we never make a real
# LLM call here, we only construct agents to inspect their tool registration.
logging.getLogger("autogen.oai.client").setLevel(logging.ERROR)

from autogen import ConversableAgent

from cmbagent.functions.registration import register_framework_docs_tools
from denario.framework_docs import (
    list_framework_documents,
    read_framework_documentation,
)

_DUMMY_LLM_CONFIG = {"config_list": [{"model": "gpt-4o", "api_key": "dummy-not-used"}]}
_EXPECTED_TOOLS = {"list_framework_documents", "read_framework_documentation"}


def _make_agent(name: str) -> ConversableAgent:
    return ConversableAgent(
        name=name,
        llm_config=dict(_DUMMY_LLM_CONFIG),
        human_input_mode="NEVER",
        code_execution_config=False,
    )


def _tool_names(agent: ConversableAgent) -> set[str]:
    cfg = agent.llm_config
    tools = cfg.get("tools") if isinstance(cfg, dict) else getattr(cfg, "tools", None)
    return {t["function"]["name"] for t in (tools or [])}


def test_direct_functions_return_real_docs():
    listing = list_framework_documents("poseidon")
    assert "POSEIDON_FORWARD_TUTORIALS_SUMMARIES" in listing
    assert "transmission_terrestrial" in listing
    assert "poseidon_coai_runtime" in listing

    runtime = read_framework_documentation("poseidon", "poseidon_coai_runtime")
    assert "create_star(R_s, T_eff, log_g, Met)" in runtime
    assert "Could not read" not in runtime

    pandexo_listing = list_framework_documents("pandexo")
    assert "pandexo_coai_runtime" in pandexo_listing
    pandexo_runtime = read_framework_documentation("pandexo", "pandexo_coai_runtime")
    assert "type='constant'" in pandexo_runtime or "type = 'constant'" in pandexo_runtime
    assert "Could not read" not in pandexo_runtime

    doc = read_framework_documentation("poseidon", "transmission_terrestrial")
    assert doc.lower().count("terrestrial") > 0
    assert "Could not read" not in doc

    # Errors must be returned as helpful text, never raised.
    bad = read_framework_documentation("poseidon", "nope_does_not_exist")
    assert "Could not read" in bad
    assert "Available document_id" in bad

    photochem_listing = list_framework_documents("photochem")
    assert "PHOTOCHEM_TUTORIALS_SUMMARIES" in photochem_listing
    assert "photochem_evoatmosphere_workflow" in photochem_listing

    photochem_doc = read_framework_documentation(
        "photochem", "photochem_overview_and_quickstart"
    )
    assert "EvoAtmosphere" in photochem_doc
    assert "Could not read" not in photochem_doc


def test_registration_targets_intended_agents():
    agents = {name: _make_agent(name) for name in
              ("planner", "plan_reviewer", "controller", "researcher")}

    registered = register_framework_docs_tools(
        planner=agents["planner"],
        plan_reviewer=agents["plan_reviewer"],
        controller=agents["controller"],
        researcher=agents["researcher"],
    )

    assert set(registered) == set(agents), (
        "expected all four agents wired, got: " + repr(registered)
    )

    for name, agent in agents.items():
        assert _EXPECTED_TOOLS.issubset(_tool_names(agent)), (
            name + " is missing docs tools in its LLM tool schema"
        )
        assert _EXPECTED_TOOLS.issubset(set(agent.function_map)), (
            name + " is missing docs tools in its executor function map"
        )


def test_engineer_is_not_wired():
    # The engineer must stay code-only: passing only the engineer registers
    # nothing on it (we simply never pass it). Calling with no agents is a no-op.
    assert register_framework_docs_tools() == []

    engineer = _make_agent("engineer")
    # Even if the registration is invoked for other agents, the engineer that
    # was not passed in keeps an empty tool surface.
    register_framework_docs_tools(planner=_make_agent("planner"))
    assert not _EXPECTED_TOOLS.issubset(_tool_names(engineer))
    assert not _EXPECTED_TOOLS.issubset(set(engineer.function_map))


def test_agent_can_invoke_registered_tool():
    controller = _make_agent("controller")
    register_framework_docs_tools(controller=controller)

    # Invoke exactly as autogen would when the model emits the tool call.
    result = controller.function_map["read_framework_documentation"](
        framework="poseidon", document_id="transmission_terrestrial"
    )
    assert "poseidon/transmission_terrestrial" in result
    assert "Could not read" not in result


def _run_all():
    tests = [
        test_direct_functions_return_real_docs,
        test_registration_targets_intended_agents,
        test_engineer_is_not_wired,
        test_agent_can_invoke_registered_tool,
    ]
    failures = 0
    for test in tests:
        try:
            test()
        except AssertionError as exc:
            failures += 1
            print("FAIL: " + test.__name__ + " -> " + str(exc))
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print("ERROR: " + test.__name__ + " -> " + repr(exc))
        else:
            print("PASS: " + test.__name__)
    if failures:
        print("\n" + str(failures) + " test(s) failed.")
        raise SystemExit(1)
    print("\nAll framework docs tool tests passed.")


if __name__ == "__main__":
    _run_all()
