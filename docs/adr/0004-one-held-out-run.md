# 0004: Tune on dev seeds, run held-out seeds once

Controls and thresholds are set on dev seeds. Held-out seeds run once; the lock hashes the report and every
decision file, and CI fails if either changes afterwards.
