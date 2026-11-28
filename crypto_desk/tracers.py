"""Writes agent trace and span events to the Crypto Desk log so the dashboard can show them live."""

import secrets
import string

from agents import Span, Trace, TracingProcessor

from .storage import write_log

ALPHANUM = string.ascii_lowercase + string.digits


def make_trace_id(tag: str) -> str:
    """'trace_<tag>0<random>', 32 chars after 'trace_'. The '0' marks where the trader's name ends."""
    tag += "0"
    return "trace_" + tag + "".join(secrets.choice(ALPHANUM) for _ in range(32 - len(tag)))


def _name(item: Trace | Span) -> str | None:
    body = item.trace_id.split("_")[1]
    return body.split("0")[0] if "0" in body else None


def _describe(span: Span, event: str) -> str:
    message = event
    data = span.span_data
    if data:
        if data.type:
            message += f" {data.type}"
        for attr in ("name", "server"):
            if getattr(data, attr, None):
                message += f" {getattr(data, attr)}"
    if span.error:
        message += f" {span.error}"
    return message


class LogTracer(TracingProcessor):
    def on_trace_start(self, trace) -> None:
        if name := _name(trace):
            write_log(name, "trace", f"Started: {trace.name}")

    def on_trace_end(self, trace) -> None:
        if name := _name(trace):
            write_log(name, "trace", f"Ended: {trace.name}")

    def on_span_start(self, span) -> None:
        if name := _name(span):
            write_log(name, span.span_data.type if span.span_data else "span", _describe(span, "Started"))

    def on_span_end(self, span) -> None:
        if name := _name(span):
            write_log(name, span.span_data.type if span.span_data else "span", _describe(span, "Ended"))

    def force_flush(self) -> None:
        pass

    def shutdown(self) -> None:
        pass
