"""Greek supermarket providers.

Importing a provider module causes its @register decorator to run,
which registers the class in the provider registry.

Implemented:
  - lidl/ → LidlProvider (Phase 4 reference implementation)
  - ab/   → ABProvider   (Phase 5)

Planned (Phase 6+):
  - sklavenitis/ → Σκλαβενίτης
  - masoutis/    → Μασούτης
  - my_market/   → My Market
"""

from app.scrapers.providers.greece.lidl import LidlProvider  # noqa: F401
from app.scrapers.providers.greece.ab import ABProvider  # noqa: F401
