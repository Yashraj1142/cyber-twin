"""Load optional agent and Twin telemetry adapters during backend startup."""

import importlib
import logging


logger = logging.getLogger(__name__)

_REGISTRATION_MODULES = (
    "backend.agent_adapters.red",
    "backend.agent_adapters.blue",
    "backend.agent_adapters.purple",
    "backend.agent_adapters.twin_telemetry",
)


def register_integrations() -> None:
    """Call each present integration module's register() hook.

    An absent module means that branch has not been merged. Import or
    registration errors are logged so one incomplete adapter does not disable
    the API, while remaining visible to developers during integration.
    """
    for module_name in _REGISTRATION_MODULES:
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as exc:
            if module_name == exc.name or module_name.startswith(f"{exc.name}."):
                logger.info("Integration module is not present yet: %s", module_name)
            else:
                logger.exception("Could not import integration dependencies for %s", module_name)
            continue
        except Exception:
            logger.exception("Could not import integration module %s", module_name)
            continue

        register = getattr(module, "register", None)
        if not callable(register):
            logger.error("Integration module %s must expose register()", module_name)
            continue
        try:
            register()
            logger.info("Registered integration module %s", module_name)
        except Exception:
            logger.exception("Integration registration failed for %s", module_name)
