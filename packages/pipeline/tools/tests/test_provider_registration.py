"""A provider is added by adding its module to a providers package with a `PROVIDERS` tuple."""

import inspect
import unittest
from importlib import import_module
from pathlib import Path
from pkgutil import iter_modules

from hephaestus import profile
from hephaestus.providers import Provider
from hephaestus.providers.registry import builtin_providers

PACKAGES = ("hephaestus.providers", *profile.current().provider_packages)


def folder(package: str) -> Path:
    return Path(next(iter(import_module(package).__path__)))


class Registration(unittest.TestCase):
    def test_no_provider_is_left_out(self):
        registered = {type(p) for p in builtin_providers()}
        forgotten = []
        for package, module in ((p, m) for p in PACKAGES for m in iter_modules([str(folder(p))])):
            found = import_module(f"{package}.{module.name}")
            for name, value in vars(found).items():
                if (inspect.isclass(value) and issubclass(value, Provider) and value.__module__ == found.__name__
                        and not inspect.isabstract(value) and value not in registered
                        and not any(c is not value and issubclass(c, value) for c in registered)):
                    forgotten.append(f"{module.name}.{name}")
        self.assertEqual([], forgotten)

    def test_a_new_module_is_enough(self):
        module = folder("muse.providers") / "zz_registration_probe.py"
        module.write_text(
            "from muse.providers.importer import FileImport\n\n\n"
            "class Probe(FileImport):\n    id = 'registration-probe'\n    order = 2000\n\n\n"
            "PROVIDERS = (Probe,)\n",
            encoding="utf-8",
        )
        self.addCleanup(module.unlink)
        self.assertEqual("registration-probe", builtin_providers()[-1].id)


if __name__ == "__main__":
    unittest.main()
