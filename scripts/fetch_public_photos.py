"""Optional local marketing assets: stock imagery, never customer endorsements."""
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1] / "frontend" / "public" / "images"
PHOTOS = {
    "business-counter.jpg": "https://images.pexels.com/photos/13736388/pexels-photo-13736388.jpeg?auto=compress&cs=tinysrgb&w=1000",
    "business-stock.jpg": "https://images.pexels.com/photos/36766877/pexels-photo-36766877.jpeg?auto=compress&cs=tinysrgb&w=1000",
}


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    for name, url in PHOTOS.items():
        destination = ROOT / name
        if destination.exists():
            print(f"Preserving existing {destination}")
            continue
        try:
            request = Request(url, headers={"User-Agent": "Mozilla/5.0 OperiLedger asset setup"})
            with urlopen(request, timeout=20) as response:
                content = response.read(5 * 1024 * 1024 + 1)
            if not content.startswith(b"\xff\xd8\xff") or len(content) > 5 * 1024 * 1024:
                raise ValueError("Download is not a bounded JPEG")
            destination.write_bytes(content)
            print(f"Saved {destination}")
        except (OSError, ValueError) as exc:
            print(f"Could not download {name}: {exc}. Use the source link in docs/WORKSPACE_RELEASE.md.")


if __name__ == "__main__":
    main()
