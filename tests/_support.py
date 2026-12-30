"""Load one module of src/innosoft_app without Flask or SPLENT installed.

The product's modules import the framework at the top. These tests only
exercise their own logic, so each import the module makes is replaced by a
stand-in for the duration of the load, and the real modules (if any) are left
untouched afterwards.
"""

import importlib.util
import sys
import types
from pathlib import Path
from unittest import mock

SRC = Path(__file__).parents[1] / "src/innosoft_app"


class Stub:
    """Accepts any attribute access or call, for module-level framework use
    (``db.Column(db.String(64))``, ``Text().with_variant(...)``...)."""

    def __init__(self, *args, **kwargs):
        pass

    def __call__(self, *args, **kwargs):
        return Stub()

    def __getattr__(self, name):
        return Stub()


def load(name, stubs=None):
    """Execute ``src/innosoft_app/<name>.py`` with ``stubs`` as its imports.

    ``stubs`` maps a dotted module name to the attributes it must provide.
    Parent packages are created as empty modules.
    """
    modules = {}
    for dotted, attrs in (stubs or {}).items():
        module = types.ModuleType(dotted)
        module.__dict__.update(attrs)
        modules[dotted] = module
    for dotted in list(modules):
        parts = dotted.split(".")
        for i in range(1, len(parts)):
            modules.setdefault(
                ".".join(parts[:i]), types.ModuleType(".".join(parts[:i]))
            )

    spec = importlib.util.spec_from_file_location(
        f"innosoft_{name}", SRC / f"{name}.py"
    )
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, modules):
        spec.loader.exec_module(module)
    return module
