"""Build the LitePad Microsoft Store package (.msix) on Windows.

Run from the repo root on the owner's PC:
    python tools/build_msix.py              # PyInstaller build + stage + makepri + makeappx
    python tools/build_msix.py --skip-pyinstaller   # reuse an existing dist/LitePad folder
    python tools/build_msix.py --stage-only         # only prepare msix_build/ (any OS, for checks)

Needs: pip install -r requirements.txt, and the Windows 10/11 SDK (makeappx.exe, makepri.exe).
Images come from store/Assets (made by tools/make_store_assets.py). Identity values are the
public Partner Center values for product "litepad" (see docs/blueprint/09-store-release.md).
The package is unsigned: the Store signs it after certification.
"""
import glob
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist", "LitePad")
STAGE = os.path.join(ROOT, "msix_build")
OUT_DIR = os.path.join(ROOT, "installer_output")
ASSETS_SRC = os.path.join(ROOT, "store", "Assets")

IDENTITY_NAME = "Smartupworld.litepad"
PUBLISHER = "CN=A10ED12C-0499-4FBE-8193-87C74DAFC0BB"
PUBLISHER_DISPLAY = "Smartupworld"
DISPLAY_NAME = "LitePad"
DESCRIPTION = "Fast, lightweight code and text editor with split panes, minimap, live error checks and offline autocomplete."


def read_version():
    """'1.0.0' in litepad.py -> '1.0.0.0' (MSIX needs four numbers)."""
    text = open(os.path.join(ROOT, "litepad.py"), encoding="utf-8").read()
    m = re.search(r'^__version__\s*=\s*"(\d+)\.(\d+)\.(\d+)"', text, re.M)
    if not m:
        raise SystemExit('litepad.py must contain __version__ = "X.Y.Z"')
    return ".".join(m.groups()) + ".0"


def manifest_xml(version):
    return f"""<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
         xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
         xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
         IgnorableNamespaces="uap rescap">
  <Identity Name="{IDENTITY_NAME}"
            Publisher="{PUBLISHER}"
            Version="{version}"
            ProcessorArchitecture="x64" />
  <Properties>
    <DisplayName>{DISPLAY_NAME}</DisplayName>
    <PublisherDisplayName>{PUBLISHER_DISPLAY}</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.17763.0" MaxVersionTested="10.0.26100.0" />
  </Dependencies>
  <Resources>
    <Resource Language="en-us" />
  </Resources>
  <Applications>
    <Application Id="LitePad" Executable="LitePad.exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="{DISPLAY_NAME}"
                          Description="{DESCRIPTION}"
                          BackgroundColor="transparent"
                          Square150x150Logo="Assets\\Square150x150Logo.png"
                          Square44x44Logo="Assets\\Square44x44Logo.png">
        <uap:DefaultTile Wide310x150Logo="Assets\\Wide310x150Logo.png"
                         Square71x71Logo="Assets\\SmallTile.png"
                         Square310x310Logo="Assets\\LargeTile.png" />
        <uap:SplashScreen Image="Assets\\SplashScreen.png" BackgroundColor="#31343A" />
      </uap:VisualElements>
    </Application>
  </Applications>
  <Capabilities>
    <rescap:Capability Name="runFullTrust" />
  </Capabilities>
</Package>
"""


def run_pyinstaller():
    cmd = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--noconsole",
        "--name", "LitePad", "--icon", os.path.join(ROOT, "icon.ico"),
        "--manifest", os.path.join(ROOT, "tools", "litepad.manifest"),  # PerMonitorV2 DPI awareness (WACK)
        "--add-data", f"{os.path.join(ROOT, 'Packages')}{os.pathsep}Packages",
        "--add-data", f"{os.path.join(ROOT, 'data')}{os.pathsep}data",
        "--add-data", f"{os.path.join(ROOT, 'icon.ico')}{os.pathsep}.",
        "--add-data", f"{os.path.join(ROOT, 'icon.png')}{os.pathsep}.",
        "--add-data", f"{os.path.join(ROOT, 'settings.json')}{os.pathsep}.",
        os.path.join(ROOT, "litepad.py"),
    ]
    subprocess.run(cmd, check=True, cwd=ROOT)


def stage(version):
    if not os.path.isdir(DIST):
        raise SystemExit(f"{DIST} not found. Run without --skip-pyinstaller first.")
    if not os.path.isdir(ASSETS_SRC):
        raise SystemExit("store/Assets missing. Run: python tools/make_store_assets.py")
    if os.path.isdir(STAGE):
        shutil.rmtree(STAGE)
    shutil.copytree(DIST, STAGE)
    shutil.copytree(ASSETS_SRC, os.path.join(STAGE, "Assets"))
    with open(os.path.join(STAGE, "AppxManifest.xml"), "w", encoding="utf-8") as f:
        f.write(manifest_xml(version))
    if not os.path.isfile(os.path.join(STAGE, "LitePad.exe")):
        raise SystemExit("LitePad.exe is not in the staged folder (PyInstaller build failed?).")


def find_tool(name):
    pats = [r"C:\Program Files (x86)\Windows Kits\10\bin\10.0*\x64\%s" % name,
            r"C:\Program Files\Windows Kits\10\bin\10.0*\x64\%s" % name]
    hits = sorted(h for p in pats for h in glob.glob(p))
    return hits[-1] if hits else None


def pack(version):
    makeappx, makepri = find_tool("makeappx.exe"), find_tool("makepri.exe")
    if not makeappx:
        raise SystemExit("makeappx.exe not found. Install the Windows 10/11 SDK.")
    if makepri:  # resources.pri lets Windows pick the right scale / target-size image
        cfg = os.path.join(STAGE, "priconfig.xml")
        subprocess.run([makepri, "createconfig", "/cf", cfg, "/dq", "en-US", "/pv", "10.0.0", "/o"], check=True)
        subprocess.run([makepri, "new", "/pr", STAGE, "/cf", cfg, "/mn", os.path.join(STAGE, "AppxManifest.xml"),
                        "/of", os.path.join(STAGE, "resources.pri"), "/o"], check=True)
        os.remove(cfg)
    else:
        print("WARNING: makepri.exe not found; building without resources.pri (icons may look blurry).")
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, f"LitePad-{version}.msix")
    if os.path.exists(out):
        os.remove(out)
    subprocess.run([makeappx, "pack", "/d", STAGE, "/p", out, "/o"], check=True)
    print("BUILT:", out)
    print("Next: run the Windows App Certification Kit on this .msix, then upload it in Partner Center.")


def main():
    args = set(sys.argv[1:])
    version = read_version()
    if "--skip-pyinstaller" not in args and "--stage-only" not in args:
        run_pyinstaller()
    stage(version)
    print("Staged:", STAGE, "version", version)
    if "--stage-only" not in args:
        pack(version)


if __name__ == "__main__":
    main()
