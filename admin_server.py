"""Entrypoint for running the admin dashboard HTTP server."""

import os
import sys

from recruit_bot.admin import main

if __name__ == "__main__":
    if not os.environ.get("ADMIN_PASSWORD"):
        # Render gives the process environment from its Dashboard, not .env.
        # Say so clearly instead of dying on an empty password.
        print(
            "ADMIN_PASSWORD is missing. Set it in the Render Dashboard "
            "(Environment) or in .env for local runs.",
            file=sys.stderr,
        )
        sys.exit(1)
    main()
