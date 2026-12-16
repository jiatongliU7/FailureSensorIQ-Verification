import asyncio
import json
from pathlib import Path
import subprocess
import sys
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

REPO = Path(__file__).resolve().parents[2]


def block_test_network(event, args):
    if event in {"socket.connect", "socket.bind", "socket.sendto", "socket.getaddrinfo",
                 "socket.gethostbyname", "socket.gethostbyaddr", "socket.getnameinfo"}:
        raise AssertionError(f"Test attempted network access: {event}")


# The test harness may start the local stdio server, but cannot use networking.
sys.addaudithook(block_test_network)


class StdioTests(unittest.IsolatedAsyncioTestCase):
    async def test_official_sdk_initialize_list_and_call(self):
        async def exercise():
            params = StdioServerParameters(command=sys.executable,
                                          args=["-B", "-m", "pump_mcp.server"], cwd=str(REPO))
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    initialized = await session.initialize()
                    self.assertEqual(initialized.serverInfo.name, "pump-v1-10-lookup")
                    listed = await session.list_tools()
                    self.assertEqual({t.name for t in listed.tools}, {"get_sensor_response", "run_simulation", "get_relation_verdict"})
                    for tool in listed.tools:
                        self.assertIsNone(tool.outputSchema)
                        self.assertLess(len(json.dumps(tool.model_dump(exclude_none=True)).encode()), 4096)
                        self.assertNotIn("model_version", tool.inputSchema["required"])
                    args = dict(fault_type="unbalance", severity=3, op="OP05", ambient_C=25,
                                experiment="steady", sensors=["vibration"])
                    results = []
                    for name in ("get_sensor_response", "run_simulation"):
                        result = await session.call_tool(name, args)
                        self.assertFalse(result.isError)
                        self.assertEqual(json.loads(result.content[0].text), result.structuredContent)
                        self.assertFalse(result.structuredContent["simulation_executed"])
                        self.assertEqual(result.structuredContent["case"]["vibration"]["r"], 1.5158272829045412)
                        results.append(result.structuredContent)
                    self.assertEqual(*results)
                    new_case=await session.call_tool("get_sensor_response",{**args,"severity":2})
                    self.assertEqual(new_case.structuredContent["source"],"lookup")
                    missing=await session.call_tool("get_sensor_response",{**args,"severity":1.75})
                    self.assertEqual(missing.structuredContent["source"],"interpolation")
                    self.assertIsNone(missing.structuredContent["case"])
                    refused=await session.call_tool("get_sensor_response",{**args,"fault_type":"bearing_damage","severity":2})
                    self.assertEqual(refused.structuredContent["status"],"NOT_APPLICABLE")
                    rejected = await session.call_tool("run_simulation", {**args, "mode": "execute_async"})
                    self.assertTrue(rejected.isError)
                    partial = await session.call_tool("get_sensor_response", {**args, "ambient_C": 15})
                    self.assertEqual(partial.structuredContent["status"], "FOUND")
                    relation = await session.call_tool("get_relation_verdict", {
                        "fault": "damaged impeller", "sensor": "pressure or vacuum"})
                    self.assertFalse(relation.isError)
                    self.assertEqual(relation.structuredContent["claim_id"], "PA027")
                    self.assertEqual(relation.structuredContent["supported_operating_points"], ["OP06", "OP08", "OP09"])
                    # A rejected call must not kill the session or launch a fallback.
                    healthy = await session.call_tool("get_sensor_response", {**args, "fault_type": "healthy", "severity": 0})
                    self.assertEqual(healthy.structuredContent["status"], "FOUND")
        await asyncio.wait_for(exercise(), timeout=30)


class GuardTests(unittest.TestCase):
    def test_service_guard_denies_dns_and_process_execution(self):
        code = """
from pump_mcp.offline_guard import install
import socket, subprocess
install()
for action in (lambda: socket.getaddrinfo('example.invalid', 443),
               lambda: subprocess.run(['matlab', '-batch', 'error'])):
    try: action()
    except PermissionError: pass
    else: raise AssertionError('Forbidden operation was allowed')
print('OFFLINE_GUARD_PASS')
"""
        result = subprocess.run([sys.executable, "-B", "-c", code], cwd=REPO,
                                text=True, capture_output=True, timeout=10, check=True)
        self.assertEqual(result.stdout.strip(), "OFFLINE_GUARD_PASS")


if __name__ == "__main__":
    unittest.main()
