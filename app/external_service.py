import random
import time
import logging

logger = logging.getLogger(__name__)


def call_external_service(dep_config: dict, data: dict, attempt: int = 1) -> dict:
    """
    Simulates an external dependency call (credit bureau, compliance service, etc.)
    Randomly fails based on simulate_failure_rate to test retry logic.
    """
    service_name = dep_config.get("name", "external_service")
    failure_rate = dep_config.get("simulate_failure_rate", 0.2)
    service_type = dep_config.get("type", "generic")

    logger.info(f"[{service_name}] Attempt {attempt}: Calling external service...")

    # Simulate network delay
    time.sleep(0.1)

    # Randomly simulate failures
    if random.random() < failure_rate:
        logger.warning(f"[{service_name}] Simulated failure on attempt {attempt}")
        raise ConnectionError(f"External service '{service_name}' failed (simulated)")

    # Return simulated enriched data
    if service_type == "credit_check":
        return {
            "service": service_name,
            "status": "success",
            "enriched": {
                "bureau_score": data.get("credit_score", 700),
                "bureau_verified": True,
                "report_id": f"RPT-{random.randint(10000, 99999)}",
            },
        }
    elif service_type == "compliance_check":
        return {
            "service": service_name,
            "status": "success",
            "enriched": {
                "compliance_verified": True,
                "blacklist_check": "clear",
                "check_id": f"COMP-{random.randint(10000, 99999)}",
            },
        }
    else:
        return {"service": service_name, "status": "success", "enriched": {}}


def call_with_retry(dep_config: dict, data: dict) -> dict:
    """
    Retries the external service call with exponential backoff.
    """
    max_attempts = dep_config.get("max_attempts", 3)
    backoff = dep_config.get("backoff_seconds", 2)

    for attempt in range(1, max_attempts + 1):
        try:
            return call_external_service(dep_config, data, attempt)
        except ConnectionError as e:
            if attempt < max_attempts:
                wait = backoff * attempt
                logger.info(f"Retrying in {wait}s... (attempt {attempt}/{max_attempts})")
                time.sleep(wait)
            else:
                raise e
