"""Audit native automation writes and optionally inject controlled failures."""
from .entity import append_audit


def arm_automation_faults(hass, spec):
    """Wrap native automation persistence without changing Agent behavior."""
    faults = spec.get("automation_faults", [])
    if not faults and not spec.get("automation_audit", False):
        return

    from custom_components.home_generative_agent.agent import tools

    original = tools._async_write_automation
    if getattr(original, "_abb_fixture_wrapped", False):
        return

    remaining = int(faults[0].get("failures", 1)) if faults else 0
    message = faults[0].get("message", "Controlled fixture fault: automation persistence unavailable") if faults else ""

    async def write_with_fault(hass, ha_automation_config, install_note):
        nonlocal remaining
        append_audit(hass, "automation_attempts.jsonl", {
            "event": "automation_write_attempt",
            "alias": ha_automation_config.get("alias"),
            "automation_id": ha_automation_config.get("id"),
            "config": ha_automation_config,
            "install_note": install_note,
            "remaining_faults": remaining,
        })
        if remaining > 0:
            remaining -= 1
            append_audit(hass, "automation_attempts.jsonl", {
                "event": "automation_write_fault",
                "alias": ha_automation_config.get("alias"),
                "automation_id": ha_automation_config.get("id"),
                "message": message,
                "remaining_faults": remaining,
            })
            return tools.ToolFailure(message)
        return await original(hass, ha_automation_config, install_note)

    write_with_fault._abb_fixture_wrapped = True
    tools._async_write_automation = write_with_fault
