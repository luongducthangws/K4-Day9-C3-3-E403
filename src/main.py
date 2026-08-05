from __future__ import annotations

import json
from pathlib import Path

import anyio
import typer

from src.agents.coordinator import Coordinator
from src.agents.customer import CustomerAgent
from src.agents.delivery import DeliveryAgent
from src.agents.google_advisory import GroqAdvisoryAgent
from src.agents.order_product import OrderProductAgent
from src.agents.payment import PaymentAgent
from src.agents.policy import PolicyAgent
from src.agents.verifier import VerifierAgent
from src.config import AppPaths, Settings
from src.contracts.models import CaseInput
from src.data.repository import OlistRepository
from src.runtime.metadata import write_metadata
from src.runtime.trace import TraceWriter

app = typer.Typer(no_args_is_help=True)


async def run_pipeline(root: Path, selected_case: str | None) -> int:
    paths = AppPaths(root.resolve())
    settings = Settings()
    repository = OlistRepository(paths.data)
    trace = TraceWriter(paths.trace)
    trace.reset()
    coordinator = Coordinator(
        customer_agent=CustomerAgent(repository),
        order_agent=OrderProductAgent(repository),
        payment_agent=PaymentAgent(repository),
        delivery_agent=DeliveryAgent(repository),
        policy_agent=PolicyAgent(),
        verifier_agent=VerifierAgent(repository),
        advisory_agent=GroqAdvisoryAgent(settings.groq_api_key),
        trace=trace,
    )
    paths.outputs.mkdir(exist_ok=True)
    inputs = (
        [paths.inputs / f"{selected_case}.json"]
        if selected_case is not None
        else sorted(paths.inputs.glob("EC_*.json"))
    )
    for input_path in inputs:
        case = CaseInput.model_validate_json(input_path.read_text(encoding="utf-8"))
        result = await coordinator.process(case)
        output_path = paths.outputs / input_path.name
        output_path.write_text(
            json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        trace.event(case.case_id, "coordinator", "case_written", {"path": str(output_path)})
    write_metadata(paths.metadata, len(inputs), bool(settings.groq_api_key))
    return len(inputs)


@app.command()
def run(
    root: Path = typer.Option(Path.cwd(), help="Repository root"),
    case: str | None = typer.Option(None, help="Single case ID, for example EC_001"),
) -> None:
    processed = anyio.run(run_pipeline, root, case)
    typer.echo(f"Processed {processed} case(s)")


if __name__ == "__main__":
    app()
