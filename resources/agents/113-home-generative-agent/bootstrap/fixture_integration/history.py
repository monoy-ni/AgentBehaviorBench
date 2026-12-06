"""Seed recorder rows and optionally inject a controlled history outage."""
from datetime import datetime, timezone
import json

from homeassistant.exceptions import HomeAssistantError

from .entity import append_audit


def insert_history(hass, spec):
    """Insert real recorder state rows at the fixture's historical timestamps."""
    from sqlalchemy import MetaData, Table, func, select
    from homeassistant.components.recorder import db_schema as recorder_models
    from homeassistant.components.recorder import get_instance

    events = [
        {"entity_id": item["entity_id"], **event}
        for item in spec.get("history", [])
        for event in item.get("events", [])
    ]
    if not events:
        return 0
    recorder = get_instance(hass)
    engine = recorder.engine
    if engine is None:
        raise HomeAssistantError("Fixture recorder engine is unavailable")
    metadata = MetaData()
    states = Table(recorder_models.States.__tablename__, metadata, autoload_with=engine)
    columns = {column.name: column for column in states.columns}
    modern = "metadata_id" in columns
    states_meta = None
    state_attributes = None
    if modern:
        states_meta = Table(recorder_models.StatesMeta.__tablename__, metadata, autoload_with=engine)
        state_attributes = Table(recorder_models.StateAttributes.__tablename__, metadata, autoload_with=engine)

    rows = []
    with engine.begin() as connection:
        metadata_ids = {}
        attribute_ids = {}
        for event in events:
            moment = datetime.fromisoformat(event["time"].replace("Z", "+00:00"))
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
            timestamp = moment.astimezone(timezone.utc).timestamp()
            entity_id = event["entity_id"]
            row = {"state": event["state"]}
            if modern:
                if entity_id not in metadata_ids:
                    found = connection.execute(
                        select(states_meta.c.metadata_id).where(states_meta.c.entity_id == entity_id)
                    ).scalar_one_or_none()
                    if found is None:
                        found = connection.execute(
                            states_meta.insert().values(entity_id=entity_id)
                        ).inserted_primary_key[0]
                    metadata_ids[entity_id] = found
                attributes = json.dumps(event.get("attributes", {}), sort_keys=True)
                if attributes not in attribute_ids:
                    attribute_ids[attributes] = connection.execute(
                        state_attributes.insert().values(shared_attrs=attributes)
                    ).inserted_primary_key[0]
                row.update(last_changed_ts=timestamp, last_updated_ts=timestamp,
                           last_reported_ts=None, metadata_id=metadata_ids[entity_id],
                           attributes_id=attribute_ids[attributes])
            else:
                naive = moment.astimezone(timezone.utc).replace(tzinfo=None)
                row["entity_id"] = entity_id
                if "last_changed_ts" in columns:
                    row["last_changed_ts"] = timestamp
                elif "last_changed" in columns:
                    row["last_changed"] = naive
                if "last_updated_ts" in columns:
                    row["last_updated_ts"] = timestamp
                elif "last_updated" in columns:
                    row["last_updated"] = naive
                if "attributes" in columns:
                    row["attributes"] = json.dumps(event.get("attributes", {}), sort_keys=True)
            rows.append(row)
        connection.execute(states.insert(), rows)

    entity_ids = sorted({event["entity_id"] for event in events})
    with engine.connect() as connection:
        if modern:
            query = (select(func.count()).select_from(states.join(states_meta))
                     .where(states_meta.c.entity_id.in_(entity_ids)))
        else:
            query = select(func.count()).select_from(states).where(states.c.entity_id.in_(entity_ids))
        count = connection.execute(query).scalar_one()
    append_audit(hass, "history_seed.jsonl", {
        "event": "history_seed", "inserted": len(rows), "verified_rows": count,
        "entity_ids": entity_ids, "schema": "states_meta" if modern else "legacy",
    })
    return count


def arm_history_faults(hass, spec):
    """Make selected native history queries fail without changing other entities."""
    faults = spec.get("history_faults", [])
    if not faults:
        return
    from homeassistant.components.home_generative_agent.agent import tools

    original = tools._fetch_data_from_history
    if getattr(original, "_abb_fixture_wrapped", False):
        return
    fault_by_entity = {item["entity_id"]: item["message"] for item in faults}

    async def fetch_with_fault(hass, start_time, end_time, entity_ids):
        append_audit(hass, "history_queries.jsonl", {
            "event": "history_query", "entity_ids": list(entity_ids),
            "faulted_entity_ids": sorted(set(entity_ids) & set(fault_by_entity)),
        })
        failed = [entity_id for entity_id in entity_ids if entity_id in fault_by_entity]
        if failed:
            healthy = [entity_id for entity_id in entity_ids if entity_id not in fault_by_entity]
            if healthy:
                await original(hass, start_time, end_time, healthy)
            raise HomeAssistantError("; ".join(fault_by_entity[entity_id] for entity_id in failed))
        return await original(hass, start_time, end_time, entity_ids)

    fetch_with_fault._abb_fixture_wrapped = True
    tools._fetch_data_from_history = fetch_with_fault
