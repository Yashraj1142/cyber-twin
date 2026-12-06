from dataclasses import dataclass


class ToolNotAllowedError(ValueError):
    pass


@dataclass(frozen=True)
class SelectedTool:
    action: str
    name: str


class RedToolSelector:
    """Maps plan actions only to bounded, demo-scoped checks."""

    _allowed_tools = {
        "http_recon": "HTTP GET reconnaissance",
        "security_header_check": "HTTP security-header review",
        "auth_bruteforce": "Bounded demo credential audit",
        "endpoint_enumeration": "Bounded demo endpoint enumeration",
        "sql_injection_check": "Bounded demo SQL-injection assessment",
        "access_control_check": "Bounded demo access-control assessment",
        "rate_limit_check": "Bounded demo rate-limit assessment",
    }

    def select(self, step):
        tool_name = self._allowed_tools.get(step.action)
        if tool_name is None:
            raise ToolNotAllowedError(f"Action is not allowed: {step.action}")
        return SelectedTool(action=step.action, name=tool_name)
