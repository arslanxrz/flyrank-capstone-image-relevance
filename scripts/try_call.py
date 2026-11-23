import sys
from pathlib import Path

from app.services.vision import call_model

print(call_model(Path(sys.argv[1])))