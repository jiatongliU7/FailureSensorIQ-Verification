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
    def verify_claims(claims: list[dict | str], dry_run: bool = False) -> dict:
        """Verify independent claims in input order using server-owned batch and call limits."""
        return {'reports': agent.batch(claims, dry_run=dry_run)}

    @mcp.tool()
    def get_simulation_requirements(asset: str, fault: str, sensor: str, conditions: str = '', question_id: str = '', simulation_config: dict | None = None) -> dict:
        """List main case request fields, missing selections and a separate literature evidence checklist."""
        return agent.requirements(dict(asset=asset, fault=fault, sensor=sensor, conditions=conditions, question_id=question_id), simulation_config=simulation_config)

    @mcp.tool()
    def prepare_simulation(asset: str, fault: str, sensor: str, conditions: str = '', question_id: str = '', dry_run: bool = False, simulation_config: dict | None = None) -> dict:
        """Retrieve physical evidence; adapt explicit execution selections to native main case JSON, no verdict."""
        return agent.prepare_simulation(dict(asset=asset, fault=fault, sensor=sensor, conditions=conditions, question_id=question_id), dry_run=dry_run, simulation_config=simulation_config)

    @mcp.tool()
    def prepare_simulation_batch(relations: list[dict], dry_run: bool = False, simulation_config: dict | None = None) -> dict:
        """Prepare independent raw relations in input order; execution selection is shared; no solver runs."""
        return {'reports': agent.prepare_batch(relations, dry_run=dry_run, simulation_config=simulation_config)}

    @mcp.tool()
    def export_simulation_input(report: dict, simulation_config: dict | None = None) -> dict:
        """Offline export of validated native main case JSON; does not retrieve or run a solver."""
        from .simulator import export_simulator_input
        return {'simulator_input': export_simulator_input(report, simulation_config)}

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
