import importlib.util
import os
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("build_msix", os.path.join(ROOT, "tools", "build_msix.py"))
build_msix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_msix)
NS = "{http://schemas.microsoft.com/appx/manifest/foundation/windows10}"


def test_version_has_four_numbers():
    parts = build_msix.read_version().split(".")
    assert len(parts) == 4 and all(p.isdigit() for p in parts)


def test_manifest_is_valid_xml_with_store_identity():
    root = ET.fromstring(build_msix.manifest_xml("1.2.3.0"))
    ident = root.find(NS + "Identity").attrib
    assert ident["Name"] == "Smartupworld.litepad"
    assert ident["Version"] == "1.2.3.0"
    assert ident["Publisher"].startswith("CN=")
    assert root.find(NS + "Properties/" + NS + "PublisherDisplayName").text == "Smartupworld"


def test_every_asset_in_manifest_exists_in_store_assets():
    root = ET.fromstring(build_msix.manifest_xml("1.0.0.0"))
    refs = [v for e in root.iter() for v in e.attrib.values() if v.startswith("Assets\\")]
    refs += [e.text for e in root.iter() if e.text and e.text.startswith("Assets\\")]
    assert refs
    for ref in refs:
        assert os.path.isfile(os.path.join(ROOT, "store", ref.replace("\\", os.sep))), ref
