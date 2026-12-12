"""IBR-FaultScreen: fault-scenario screening for grids with inverter-based resources."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("ibr-faultscreen")
except PackageNotFoundError:  # running from source without installing
    __version__ = "0.0.0"

# Citation and attribution shown in every dashboard and report footer
AUTHOR = "Shaibu Ibrahim, P.E."
LICENSE = "GPL-3.0-or-later"
SOFTWARE_DOI = "10.5281/zenodo.23290219"  # all versions: resolves to the latest release
DATASET_DOI = "10.5281/zenodo.23290449"   # demo datasets, all versions
REPO_URL = "https://github.com/ishaibu/ibr-faultscreen"
