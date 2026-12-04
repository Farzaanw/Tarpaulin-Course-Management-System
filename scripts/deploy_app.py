"""Deploy the App Engine service using local runtime secrets."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path


PROJECT_ID = "h1-farzaanw"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
APP_YAML = PROJECT_ROOT / "app.yaml"


def build_deployment_yaml(base_yaml: str, client_secret: str) -> str:
    if "env_variables:" not in base_yaml:
        raise ValueError("app.yaml must define env_variables")
    return base_yaml.rstrip() + (
        "\n  AUTH0_CLIENT_SECRET: " + json.dumps(client_secret) + "\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Deploy the HW6 App Engine service using the sourced .env."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate deployment configuration without deploying.",
    )
    args = parser.parse_args()

    client_secret = os.environ.get("AUTH0_CLIENT_SECRET")
    if not client_secret:
        parser.error("Source .env first; AUTH0_CLIENT_SECRET is not set")

    deployment_yaml = build_deployment_yaml(
        APP_YAML.read_text(), client_secret
    )
    if args.dry_run:
        print("Deployment config validated for service hw6.")
        return

    temporary_config = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=PROJECT_ROOT,
            prefix=".app-deploy-",
            suffix=".yaml",
            delete=False,
        ) as config_file:
            temporary_config = Path(config_file.name)
            os.chmod(temporary_config, 0o600)
            config_file.write(deployment_yaml)

        subprocess.run(
            [
                "gcloud",
                "app",
                "deploy",
                str(temporary_config),
                f"--project={PROJECT_ID}",
            ],
            cwd=PROJECT_ROOT,
            check=True,
        )
    finally:
        if temporary_config:
            temporary_config.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
