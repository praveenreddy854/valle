from __future__ import annotations

import os
import unittest
from typing import Any
from unittest.mock import Mock, patch

from valle.brain.agent.client import AgentPiClient, AgentPiClientError
from valle.brain.agent.config import AgentConfig
from valle.brain.agent.runner import _build_llm, _prepare_crewai_runtime


class FakeLLM:
    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs


class AgentRunnerTest(unittest.TestCase):
    def test_openai_v1_endpoint_uses_openai_compatible_provider(self) -> None:
        config = AgentConfig(
            azure_api_key="key",
            azure_deployment="gpt-5.4",
            azure_endpoint="https://example.services.ai.azure.com/openai/v1",
        )

        llm = _build_llm(FakeLLM, config)

        self.assertEqual(llm.kwargs["model"], "gpt-5.4")
        self.assertEqual(llm.kwargs["provider"], "openai")
        self.assertEqual(
            llm.kwargs["base_url"],
            "https://example.services.ai.azure.com/openai/v1",
        )
        self.assertNotIn("api_version", llm.kwargs)

    def test_deployments_endpoint_uses_native_azure_provider(self) -> None:
        config = AgentConfig(
            azure_api_key="key",
            azure_deployment="gpt-4o-mini",
            azure_endpoint=(
                "https://valle-ai.openai.azure.com/openai/deployments/gpt-4o-mini"
            ),
            azure_api_version="2024-06-01",
        )

        llm = _build_llm(FakeLLM, config)

        self.assertEqual(llm.kwargs["model"], "azure/gpt-4o-mini")
        self.assertEqual(llm.kwargs["endpoint"], config.azure_endpoint)
        self.assertEqual(llm.kwargs["api_version"], "2024-06-01")

    def test_anthropic_provider_uses_claude_model(self) -> None:
        config = AgentConfig(
            llm_provider="anthropic",
            anthropic_api_key="key",
            anthropic_model="claude-opus-5-5",
        )

        llm = _build_llm(FakeLLM, config)

        self.assertEqual(llm.kwargs["model"], "anthropic/claude-opus-5-5")
        self.assertEqual(llm.kwargs["api_key"], "key")
        self.assertNotIn("temperature", llm.kwargs)

    def test_nvidia_provider_uses_openai_compatible_endpoint(self) -> None:
        config = AgentConfig(llm_provider="nvidia", nvidia_api_key="nvapi-x")

        llm = _build_llm(FakeLLM, config)

        self.assertEqual(llm.kwargs["model"], "moonshotai/kimi-k3.1-pro")
        self.assertEqual(llm.kwargs["provider"], "openai")
        self.assertEqual(llm.kwargs["base_url"], "https://integrate.api.nvidia.com/v1")
        self.assertEqual(llm.kwargs["api_key"], "nvapi-x")

    def test_nvidia_provider_requires_api_key(self) -> None:
        with self.assertRaisesRegex(ValueError, "NVIDIA_API_KEY"):
            AgentConfig(llm_provider="nvidia").validate()

    def test_anthropic_provider_requires_api_key(self) -> None:
        with self.assertRaisesRegex(ValueError, "ANTHROPIC_API_KEY"):
            AgentConfig(llm_provider="anthropic").validate()

    def test_unknown_provider_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "VALLE_LLM_PROVIDER"):
            AgentConfig(llm_provider="gemini").validate()

    def test_pi_agent_api_probe_accepts_missing_goal_400(self) -> None:
        response = Mock(status_code=400, text='{"error":"mission goal is required"}')
        requests = Mock(post=Mock(return_value=response))
        with patch("valle.brain.agent.client._requests", return_value=requests):
            AgentPiClient("http://pi.local:8080").validate_agent_api()

    def test_pi_agent_api_probe_explains_404(self) -> None:
        response = Mock(status_code=404, text="not found")
        requests = Mock(post=Mock(return_value=response))
        with patch("valle.brain.agent.client._requests", return_value=requests):
            with self.assertRaises(AgentPiClientError) as raised:
                AgentPiClient("http://127.0.0.1:8090").validate_agent_api()

        self.assertIn("VALLE_PI_BASE_URL", str(raised.exception))

    def test_prepare_crewai_runtime_disables_crewai_external_tracing_by_default(self) -> None:
        with patch.dict(
            "os.environ",
            {
                "CREWAI_TRACING_ENABLED": "",
                "CREWAI_DISABLE_TELEMETRY": "",
                "CREWAI_DISABLE_TRACKING": "",
            },
            clear=True,
        ):
            _prepare_crewai_runtime()

            self.assertEqual(os.environ["CREWAI_TRACING_ENABLED"], "false")
            self.assertEqual(os.environ["CREWAI_DISABLE_TELEMETRY"], "true")
            self.assertEqual(os.environ["CREWAI_DISABLE_TRACKING"], "true")

        with patch.dict("os.environ", {}, clear=True):
            _prepare_crewai_runtime()

            self.assertEqual(os.environ["CREWAI_TRACING_ENABLED"], "false")
            self.assertEqual(os.environ["CREWAI_DISABLE_TELEMETRY"], "true")
            self.assertEqual(os.environ["CREWAI_DISABLE_TRACKING"], "true")


if __name__ == "__main__":
    unittest.main()


class RunAgentSetupFailureTest(unittest.TestCase):
    def test_setup_failure_is_recorded_and_notified(self) -> None:
        import tempfile
        from valle.brain.agent import runner
        from valle.brain.runs import RunStore

        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"VALLE_RUNS_FILE": f"{tmp}/r.jsonl"}), \
                 patch.object(runner, "_run_agent", side_effect=RuntimeError("Pi offline")), \
                 patch.object(runner, "notify_mission_result") as notify:
                with self.assertRaises(RuntimeError):
                    runner.run_agent(AgentConfig(), {"goal": "check doors"})
                runs = RunStore.from_env().list()
        self.assertEqual(runs[0]["status"], "failed")
        self.assertIn("Pi offline", runs[0]["error"])
        notify.assert_called_once()
