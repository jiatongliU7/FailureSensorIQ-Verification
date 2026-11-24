"""Optional official MCP v1 SDK adapter, stdio transport."""
def create_mcp(agent):
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP('FailureSensorIQ Literature Agent')

    @mcp.tool()
    def search_literature(query: str) -> dict:
        """Search configured literature providers; returns sources and retrieval diagnostics."""
        return agent.search(query)

    @mcp.tool()
    def verify_claim(claim: str, asset: str = '', fault: str = '', sensor: str = '', conditions: str = '', question_id: str = '', dry_run: bool = False) -> dict:
        """Verify a precise proposition using source quotations. May return INCONCLUSIVE."""
        return agent.verify(dict(claim=claim, asset=asset, fault=fault, sensor=sensor, conditions=conditions, question_id=question_id), dry_run=dry_run)

    @mcp.tool()
    def get_simulation_requirements(asset: str, fault: str, sensor: str, conditions: str = '', question_id: str = '') -> dict:
        """Deterministically list required simulator fields and retrieval targets; all values start unknown."""
        return agent.requirements(dict(asset=asset, fault=fault, sensor=sensor, conditions=conditions, question_id=question_id))

    @mcp.tool()
    def prepare_simulation(asset: str, fault: str, sensor: str, conditions: str = '', question_id: str = '', dry_run: bool = False) -> dict:
        """Retrieve and extract physical parameters for a raw relation; returns missing inputs and provenance, no verdict."""
        return agent.prepare_simulation(dict(asset=asset, fault=fault, sensor=sensor, conditions=conditions, question_id=question_id), dry_run=dry_run)

    @mcp.tool()
    def get_evidence(evidence_id: str) -> dict:
        """Retrieve an evidence card with original quotes and page/sentence locators."""
        return agent.store.get('evidence', evidence_id)

    @mcp.tool()
    def get_verification_report(run_id: str) -> dict:
        """Retrieve a saved verification report and provenance."""
        return agent.store.get('report', run_id)

    @mcp.tool()
    def get_run_trace(run_id: str) -> dict:
        """Read durable tool events, round progress and stop reason for a verification run."""
        return agent.store.events(run_id)

    return mcp
