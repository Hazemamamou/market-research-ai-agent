import re
from collections.abc import Iterable, Mapping

CITATION_PATTERN = re.compile(r"\[S\d+\]")


def validate_citations(
    report: str,
    source_ids: Iterable[str],
) -> dict[str, object]:
    known_ids = set(source_ids)

    cited_ids = {match.strip("[]") for match in CITATION_PATTERN.findall(report)}

    missing = sorted(cited_ids - known_ids)

    return {
        "valid": not missing,
        "cited_ids": sorted(cited_ids),
        "unknown_ids": missing,
    }


CITATION_LINK_PATTERN = re.compile(r"\[(S\d+)\]\(([^)\s]+)\)")


def validate_citation_links(
    report: str,
    source_urls: Mapping[str, str],
) -> dict[str, object]:
    """Check that each Markdown citation `[S1](url)` links to its registered URL.

    Matches the Phase 6 report format. Like `validate_citations`, this proves
    integrity only; it does not prove the source supports the claim.
    """
    unknown_ids: set[str] = set()
    mismatched: set[tuple[str, str]] = set()

    for source_id, url in CITATION_LINK_PATTERN.findall(report):
        expected = source_urls.get(source_id)

        if expected is None:
            unknown_ids.add(source_id)
        elif url != expected:
            mismatched.add((source_id, url))

    return {
        "valid": not unknown_ids and not mismatched,
        "unknown_ids": sorted(unknown_ids),
        "mismatched_links": sorted(mismatched),
    }
