import sys
import urllib.error
import urllib.request

import yaml


def call(base: str, method: str, path: str) -> tuple[int, str]:
    request = urllib.request.Request(base + path, method=method,
                                     data=b"" if method == "POST" else None)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def main() -> None:
    manifest = yaml.safe_load(open("capstone.yaml", encoding="utf-8"))
    base = manifest["base_url"].rstrip("/")
    failures = 0
    for ep in manifest["endpoints"]:
        status, body = call(base, ep["method"], ep["path"])
        missing = [text for text in ep.get("contains", []) if text not in body]
        ok = status == ep["expect"] and not missing
        failures += not ok
        extra = f"  (missing: {missing})" if missing else ""
        print(f"{'OK  ' if ok else 'FAIL'} {ep['method']:<5} {ep['path']:<45} {status}{extra}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()