"""Shared filter semantics: scope is always ANDed with user filters."""

from __future__ import annotations

from datetime import date
from typing import Any, Callable

from .config import Condition, Filter, Group, Metadata
from .errors import AccessDenied, ConfigurationError


def typed(value: Any, kind: str) -> Any:
    valid = {
        "string": lambda v: isinstance(v, str),
        "integer": lambda v: type(v) is int,
        "number": lambda v: type(v) in (int, float),
        "boolean": lambda v: type(v) is bool,
        "date": lambda v: isinstance(v, str),
    }
    if not valid[kind](value):
        raise ConfigurationError(f"Expected metadata/parameter type {kind}")
    if kind == "date":
        try:
            # fromisoformat also accepts 20260928 and week dates, which do not compare as text.
            if date.fromisoformat(value).isoformat() != value:
                raise ValueError("Not YYYY-MM-DD")
        except ValueError as exc:
            raise ConfigurationError("Dates must be ISO YYYY-MM-DD") from exc
    if kind == "number":
        import math

        if not math.isfinite(value):
            raise ConfigurationError("Numeric values must be finite")
    return value


def validate_metadata(values: dict[str, Any], schema: Metadata) -> dict[str, Any]:
    if set(values) - schema.fields.keys():
        raise ConfigurationError("Unknown metadata field")
    for name, rule in schema.fields.items():
        if name not in values:
            if rule.required:
                raise ConfigurationError(f"Required metadata missing: {name}")
        else:
            typed(values[name], rule.type)
    return dict(values)


def validate_filter(filters: Filter | None, schema: Metadata, depth: int = 0) -> None:
    if filters is None:
        return
    if depth > 8:
        raise ConfigurationError("Filter nesting exceeds 8 levels")
    if isinstance(filters, Group):
        for child in filters.conditions:
            validate_filter(child, schema, depth + 1)
        return
    rule = schema.fields.get(filters.field)
    if rule is None or filters.op not in rule.operators:
        raise ConfigurationError("Unknown filter field or disallowed operator")
    if filters.op == "in":
        if not isinstance(filters.value, list) or not 1 <= len(filters.value) <= 100:
            raise ConfigurationError("in requires 1-100 values")
        for value in filters.value:
            typed(value, rule.type)
    else:
        typed(filters.value, rule.type)
    if filters.op not in ("eq", "in") and rule.type == "boolean":
        raise ConfigurationError("Boolean range filters are unsupported")


def combine(schema: Metadata, scope: dict[str, Any], user: Filter | None = None) -> Filter | None:
    validate_filter(user, schema)
    validate_filter(schema.mandatory_filter, schema)
    terms: list[Filter] = []
    if schema.mandatory_filter:
        terms.append(schema.mandatory_filter)
    for field in schema.scope_fields:
        if field not in scope:
            raise AccessDenied(f"Trusted scope required: {field}")
        typed(scope[field], schema.fields[field].type)
        terms.append(Condition(field=field, value=scope[field]))
    if user:
        terms.append(user)
    return Group(op="and", conditions=terms) if terms else None


def matches(values: dict[str, Any], filters: Filter | None) -> bool:
    if filters is None:
        return True
    if isinstance(filters, Group):
        results = (matches(values, c) for c in filters.conditions)
        return all(results) if filters.op == "and" else any(results)
    if filters.field not in values:
        return False
    actual, expected = values[filters.field], filters.value
    if filters.op == "eq":
        return actual == expected
    if filters.op == "in":
        return actual in expected
    return {
        "gt": lambda: actual > expected,
        "gte": lambda: actual >= expected,
        "lt": lambda: actual < expected,
        "lte": lambda: actual <= expected,
    }[filters.op]()


def elastic_filter(filters: Filter | None) -> dict[str, Any]:
    if filters is None:
        return {"match_all": {}}
    if isinstance(filters, Group):
        key = "filter" if filters.op == "and" else "should"
        result: dict[str, Any] = {key: [elastic_filter(x) for x in filters.conditions]}
        if key == "should":
            result["minimum_should_match"] = 1
        return {"bool": result}
    field = f"metadata.{filters.field}"
    if filters.op == "eq":
        return {"term": {field: filters.value}}
    if filters.op == "in":
        return {"terms": {field: filters.value}}
    return {"range": {field: {filters.op: filters.value}}}


def _qdrant_condition(filters: Filter | None, schema: Metadata) -> Any:
    from qdrant_client import models as m

    if filters is None:
        return None
    if isinstance(filters, Group):
        children = [_qdrant_condition(x, schema) for x in filters.conditions]
        return m.Filter(must=children) if filters.op == "and" else m.Filter(should=children)
    key = f"metadata.{filters.field}"
    if schema.fields[filters.field].type == "date" and filters.op in ("eq", "in"):
        values = filters.value if filters.op == "in" else [filters.value]
        clauses = [
            m.FieldCondition(
                key=key, range=m.DatetimeRange(gte=value + "T00:00:00Z", lte=value + "T00:00:00Z")
            )
            for value in values
        ]
        return m.Filter(should=clauses)
    if filters.op == "eq":
        # MatchValue does not accept float: equality is an inclusive numeric range.
        if type(filters.value) is float:
            return m.FieldCondition(key=key, range=m.Range(gte=filters.value, lte=filters.value))
        return m.FieldCondition(key=key, match=m.MatchValue(value=filters.value))
    if filters.op == "in":
        return m.Filter(
            should=[_qdrant_condition(Condition(field=filters.field, value=x), schema) for x in filters.value]
        )
    if schema.fields[filters.field].type == "date":
        return m.FieldCondition(key=key, range=m.DatetimeRange(**{filters.op: filters.value + "T00:00:00Z"}))
    if schema.fields[filters.field].type == "string":
        raise ConfigurationError("Qdrant does not support string range filters")
    return m.FieldCondition(key=key, range=m.Range(**{filters.op: filters.value}))


def sql_field(name: str, metadata_column: Any, schema: Metadata) -> Any:
    """One metadata value with its declared type. Queries and indexes must use the same expression."""
    expr = metadata_column[name]
    return {"integer": expr.as_integer, "number": expr.as_float, "boolean": expr.as_boolean}.get(
        schema.fields[name].type, expr.as_string
    )()


def sql_filter(filters: Filter | None, metadata_column: Any, schema: Metadata) -> Any:
    return sql_where(filters, lambda name: sql_field(name, metadata_column, schema))


def sql_where(filters: Filter | None, field: Callable[[str], Any]) -> Any:
    """The filter as SQL. `field` gives the typed expression that holds one metadata value."""
    from sqlalchemy import and_, or_, true

    if filters is None:
        return true()
    if isinstance(filters, Group):
        clauses = [sql_where(x, field) for x in filters.conditions]
        return and_(*clauses) if filters.op == "and" else or_(*clauses)
    expr, value = field(filters.field), filters.value
    return {
        "eq": lambda: expr == value,
        "in": lambda: expr.in_(value),
        "gt": lambda: expr > value,
        "gte": lambda: expr >= value,
        "lt": lambda: expr < value,
        "lte": lambda: expr <= value,
    }[filters.op]()


def qdrant_filter(filters: Filter | None, schema: Metadata) -> Any:
    from qdrant_client import models as m

    condition = _qdrant_condition(filters, schema)
    if condition is None or isinstance(condition, m.Filter):
        return condition
    return m.Filter(must=[condition])
