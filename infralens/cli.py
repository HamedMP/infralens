"""Infralens CLI entry point."""

import sys

from infralens.config import get_configured_providers, load_env, ENV_FILE


def main():
    """Main entry point for infralens command."""
    load_env()

    args = sys.argv[1:]

    if args and args[0] == "setup":
        run_setup()
    elif args and args[0] == "fetch":
        run_fetch()
    else:
        # Check if any providers are configured
        configured = get_configured_providers()
        if not any(configured.values()) and not ENV_FILE.exists():
            # First run - launch setup wizard
            run_setup()
        else:
            # Launch TUI
            from infralens.app import InfralensApp
            app = InfralensApp()
            app.run()


def run_setup():
    """Launch the setup wizard."""
    from infralens.setup import SetupApp
    app = SetupApp()
    app.run()


def run_fetch():
    """Run the data fetcher."""
    # Import here to avoid loading fetch module unless needed
    from infralens import fetch
    fetch.fetch_all()


if __name__ == "__main__":
    main()
