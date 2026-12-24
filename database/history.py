"""Keep all distinct label intervals, including conflicting evidence."""

from .normalization import (
    array,
    fields,
    flag,
    instant,
    number,
    text,
    unique,
    utc,
    warning,
)


def normalize_labels(labels: dict) -> dict:
    fields(labels, "labels_version simulated actors")
    text(labels["labels_version"])
    flag(labels["simulated"])
    actors = []
    for actor in array(labels["actors"]):
        fields(actor, "author_id type name role valid_from valid_to source")
        number(actor["author_id"])
        for key in ("name", "role", "source"):
            text(actor[key])
        if actor["type"] not in ("ai", "human", "unknown"):
            raise ValueError("Недопустимый тип автора")
        row = dict(actor, valid_from=utc(actor["valid_from"]))
        if row["valid_to"] is not None:
            row["valid_to"] = utc(row["valid_to"])
            if instant(row["valid_from"]) >= instant(row["valid_to"]):
                raise ValueError("Недопустимый период метки")
        actors.append(row)
    return dict(
        labels,
        actors=sorted(
            unique(actors), key=lambda a: (a["author_id"], instant(a["valid_from"]))
        ),
    )


def conflicts(mrs: list, actors: list) -> list:
    by_author = {}
    for actor in actors:
        by_author.setdefault(actor["author_id"], []).append(
            (
                instant(actor["valid_from"]),
                instant(actor["valid_to"]) if actor["valid_to"] else None,
            )
        )
    warnings = []
    for mr in mrs:
        if mr["created_at"] is None:
            continue
        created = instant(mr["created_at"])
        if (
            sum(
                start <= created and (end is None or created < end)
                for start, end in by_author.get(mr["author_id"], [])
            )
            > 1
        ):
            warnings.append(
                warning(
                    "ambiguous_label",
                    "Несколько действующих меток автора",
                    mr["project_id"],
                    mr["mr_id"],
                )
            )
    return warnings
