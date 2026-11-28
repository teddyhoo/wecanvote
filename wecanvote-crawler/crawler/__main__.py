"""Allow running as `python -m crawler`."""
from crawler.cli import main
import sys

sys.exit(main())
