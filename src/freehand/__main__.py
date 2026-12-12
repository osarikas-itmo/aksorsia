import sys

import os

if os.environ.get("AKSORSIA_APP") == "1":
    from aksorsia.cli import main
else:
    from freehand.cli import main

sys.exit(main())
