import os

from agents import set_trace_processors

from fi_instrumentation import register

from fi_instrumentation.fi_types import ProjectType

from traceai_openai_agents import (
    OpenAIAgentsInstrumentor
)


def configure_tracing():

    # Remove the default OpenAI trace exporter.
    set_trace_processors([])

    enabled = (
        os.getenv("FI_TRACING_ENABLED", "false")
        .strip()
        .lower() == "true"
    )

    if not enabled:

        print("Future AGI tracing is disabled.")

        return None

    api_key = os.getenv("FI_API_KEY")
    secret_key = os.getenv("FI_SECRET_KEY")

    if not api_key or not secret_key:

        raise ValueError(
            "Future AGI API key or secret key is missing."
        )

    project_name = os.getenv(
        "FI_PROJECT_NAME",
        "paypilot-ai"
    )

    # Configure the Future AGI trace provider.
    trace_provider = register(
        project_type=ProjectType.OBSERVE,
        project_name=project_name
    )

    # Connect the OpenAI Agents SDK to Future AGI.
    OpenAIAgentsInstrumentor().instrument(
        tracer_provider=trace_provider,
        exclusive_processor=True
    )

    print(
        f"Future AGI tracing enabled: {project_name}"
    )

    return trace_provider