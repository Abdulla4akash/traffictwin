"""Recreate the downloadable example using only the six approved synthetic scenarios."""

from __future__ import annotations

import argparse
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

from traffictwin.demo.workspace import initialise_workspace
from traffictwin.release.deployment import SyntheticStaticSiteManifest, stage_synthetic_demo_site

ARCHIVE = Path(__file__).resolve().parents[1] / "examples" / "TrafficTwin-demo.zip"


def pack_site(site: Path, manifest: SyntheticStaticSiteManifest) -> bytes:
    """Archive just the staged pages and manifest with fixed names, times and permissions."""

    members = [artifact.path for artifact in manifest.artifacts] + ["site-manifest.json"]
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        for name in sorted(members):
            source = site / name
            if Path(name).name != name or source.is_symlink() or not source.is_file():
                raise ValueError(f"Unexpected demo member: {name}")
            # Use the standard fixed ZipInfo epoch and store bytes without zlib variance.
            member = ZipInfo(f"TrafficTwin-demo/{name}")
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            archive.writestr(member, source.read_bytes())
    return output.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the example is stale.")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="tt-offline-") as folder:
        workspace, site = Path(folder) / "workspace", Path(folder) / "site"
        initialise_workspace(workspace, starter=True)
        manifest = stage_synthetic_demo_site(workspace, site)
        bundle = pack_site(site, manifest)
    if args.check:
        if not ARCHIVE.is_file() or ARCHIVE.read_bytes() != bundle:
            raise SystemExit("Run python scripts/build_example_archive.py to refresh the example.")
        print("Offline example matches the synthetic demo.")
    else:
        ARCHIVE.write_bytes(bundle)
        print(f"Wrote {ARCHIVE.name} ({len(bundle):,} bytes).")


if __name__ == "__main__":
    main()
