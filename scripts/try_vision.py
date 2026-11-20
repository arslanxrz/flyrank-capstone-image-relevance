import sys
from pathlib import Path
from app.services.vision import describe_image

result = describe_image(Path(sys.argv[1]))
print(result.analysis if result.analysis else f"FAILED: {result.error}")
for call in result.calls:
    print(call)