# authlib (used by schwab-py) sets its own deprecation warnings to "always" show when it's first
# imported, which overrides pyproject's filterwarnings. Importing it here, before pytest collects
# the tests, lets those filters take priority again.
import authlib.deprecate  # noqa: F401
