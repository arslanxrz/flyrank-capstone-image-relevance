import sys
from pathlib import Path

from pydantic import ValidationError

from app.schemas import ImageAnalysis
from app.services.vision import call_model

path = Path(sys.argv[1])
print(path)
text, in_tok, out_tok = call_model(path)
print("RAW:", text)
print("TOKENS:", in_tok, out_tok)
try:
    print(ImageAnalysis.model_validate_json(text))
except ValidationError as error:
    print("INVALID:", error)