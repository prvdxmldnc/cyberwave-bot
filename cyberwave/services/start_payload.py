from dataclasses import dataclass


@dataclass(slots=True)
class ParsedStartPayload:
    kind: str
    token: str


def parse_start_payload(args: str | None) -> ParsedStartPayload | None:
    if not args:
        return None
    for prefix in ('u_', 'c_', 'web_'):
        if args.startswith(prefix) and len(args) > len(prefix):
            return ParsedStartPayload(kind=prefix[:-1], token=args[len(prefix):])
    return None
