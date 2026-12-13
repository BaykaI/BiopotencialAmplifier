"""Обозначения семейства eeg по журналу КД. Классы ОК 012-93 по назначению узла и ширине платы."""
import os
from pathlib import Path

ASSEMBLY = "МГТУ.468731.362"
BOARD = "МГТУ.758755.361"
REVISION = "R8"
OUTPUT = Path(os.environ.get("SCHEMES_OUTPUT", Path(__file__).resolve().parent / "output"))
