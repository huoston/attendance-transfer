"""Create the fixture directory expected by the packaged smoke check."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.factories import make_critical_inputs, make_inputs, make_international_inputs
from tests.compatibility_fixtures import make_compatibility_inputs

if __name__ == "__main__":
    make_international_inputs(Path(sys.argv[1]) / "incident")
    make_inputs(Path(sys.argv[1]) / "inputs")
    make_critical_inputs(Path(sys.argv[1]) / "critical" / "inputs")
    make_compatibility_inputs(Path(sys.argv[1]) / "compatibility" / "inputs")
